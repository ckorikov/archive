#!/usr/bin/env python3
"""Fetch publications from Zotero and save to publications.json."""

import logging
import os
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from itertools import batched
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import click
from pyzotero import zotero

from enrich_metadata import enrich_author_orcids, resolve_short_dois
from models import Artifact, Publication, PublicationsData, get_static_data_dir
from parse_zotero import empty_to_none as empty_to_none
from parse_zotero import extract_related_keys as extract_related_keys
from parse_zotero import normalize_language as normalize_language
from parse_zotero import parse_date as parse_date
from parse_zotero import parse_item

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ZoteroFetcherConfig:
    """Zotero API configuration."""

    api_key: str
    library_id: int
    library_type: str = "user"
    retries: int = 3

    @classmethod
    def from_env(cls) -> ZoteroFetcherConfig:
        api_key = os.environ.get("ZOTERO_API_KEY")
        library_id = os.environ.get("ZOTERO_LIBRARY_ID")
        if not api_key or not library_id:
            raise SystemExit("Missing ZOTERO_API_KEY or ZOTERO_LIBRARY_ID.\nSet credentials in .env (see README).")
        return cls(
            api_key=api_key,
            library_id=int(library_id),
            library_type=os.environ.get("ZOTERO_LIBRARY_TYPE", "user"),
        )


SKIP_TYPES = {"attachment", "note"}
PRIMARY_TYPES = {"journalArticle", "conferencePaper", "report"}
PREPRINT_TYPE = "preprint"
# Zotero itemType -> artifact kind for the two halves of one event.
EVENT_KINDS = {"presentation": "slides", "videoRecording": "video"}


def _merge_related(
    publications: list[Publication],
    relations: dict[str, list[str]],
    fold: Callable[[Publication, Publication], str | None],
    label: str,
) -> list[Publication]:
    """Walk Related Item pairs; `fold` collapses a pair and returns the id to drop.

    `fold(pub, related)` applies its policy (which is primary, what to copy) and
    returns the secondary's id, or None if the pair doesn't apply. Already-dropped
    records are skipped, so bidirectional relations collapse once.
    """
    by_key = {p.id: p for p in publications}
    dropped: set[str] = set()
    # Lazy on purpose: `dropped` is consulted as the walk reaches each pair.
    pairs = (
        (pub, by_key[key])
        for pub in publications
        for key in relations.get(pub.id, [])
        if pub.id not in dropped and key in by_key and key not in dropped
    )
    for pub, related in pairs:
        if secondary := fold(pub, related):
            dropped.add(secondary)
    if dropped:
        log.info(f"Merged {len(dropped)} {label}")
    return [p for p in publications if p.id not in dropped]


def merge_preprints(
    publications: list[Publication],
    relations: dict[str, list[str]],
) -> list[Publication]:
    """Add a preprint's arXiv link to its published version, then drop the preprint."""

    def fold(pub: Publication, related: Publication) -> str | None:
        if pub.type == PREPRINT_TYPE and related.type in PRIMARY_TYPES:
            preprint, primary = pub, related
        elif related.type == PREPRINT_TYPE and pub.type in PRIMARY_TYPES:
            preprint, primary = related, pub
        else:
            return None
        kind = (
            "arxiv"
            if preprint.arxiv_id or (preprint.url and urlsplit(preprint.url).hostname == "arxiv.org")
            else "preprint"
        )
        if preprint.arxiv_id:
            primary.arxiv_id = primary.arxiv_id or preprint.arxiv_id
        add_related_artifact(primary, kind, preprint)
        merge_related_ids(primary, preprint)
        return preprint.id

    return _merge_related(publications, relations, fold, "preprint(s) into published versions")


def merge_event_artifacts(
    publications: list[Publication],
    relations: dict[str, list[str]],
) -> list[Publication]:
    """Collapse a linked presentation+video into one card; drop the video.

    The presentation becomes the card and keeps both links as `artifacts`
    (slides, video) — unlike a preprint, the secondary link is not lost.
    """

    def fold(pub: Publication, related: Publication) -> str | None:
        types = {pub.type, related.type}
        if types != set(EVENT_KINDS):
            return None
        slides, video = (pub, related) if pub.type == "presentation" else (related, pub)
        for item in (slides, video):
            add_related_artifact(slides, EVENT_KINDS[item.type], item)
        merge_related_ids(slides, video)
        return video.id

    return _merge_related(publications, relations, fold, "event video(s) into presentation cards")


def add_related_artifact(primary: Publication, kind: str, source: Publication) -> None:
    """Keep a source link and its identity, avoiding duplicate artifact links."""
    url = source.reference_url
    if not url or any(a.kind == kind and a.url == url for a in primary.artifacts):
        return
    primary.artifacts.append(
        Artifact(kind=kind, url=url, source_id=source.id, doi=source.doi, arxiv_id=source.arxiv_id)
    )


def merge_related_ids(primary: Publication, source: Publication) -> None:
    """Preserve relationships from both records, excluding self references."""
    primary.related_ids = list(
        dict.fromkeys(key for key in [*primary.related_ids, source.id, *source.related_ids] if key != primary.id)
    )


def fetch_from_zotero(config: ZoteroFetcherConfig) -> list[dict[str, Any]]:
    """Fetch full publication data in pages, preserving the API's sort order."""
    log.info(f"Fetching from Zotero library {config.library_id}")
    for attempt in range(config.retries):
        try:
            zt = zotero.Zotero(config.library_id, config.library_type, config.api_key)
            zt.add_parameters(sort="date", format="json", include="data", limit=100)
            items = fetch_publication_pages(zt)
            items = fetch_full_items(zt, items)
            log.info(f"Fetched {len(items)} publications")
            return items
        except Exception:
            if attempt + 1 == config.retries:
                raise
            log.warning("Zotero fetch failed, retrying", exc_info=True)
            time.sleep(2**attempt)
    raise RuntimeError("No Zotero fetch attempts configured")


def fetch_publication_pages(zt: zotero.Zotero) -> list[dict[str, Any]]:
    """Read every page, rejecting invalid responses before saving any results."""
    items: list[dict[str, Any]] = []
    page = zt.publications()
    while True:
        if not isinstance(page, list) or any(
            not isinstance(item, dict) or not isinstance(item.get("data"), dict) for item in page
        ):
            raise RuntimeError("Unexpected Zotero publications response")
        items.extend(page)
        if not zt.links.get("next"):
            return items
        page = zt.follow()


def fetch_full_items(zt: zotero.Zotero, publications: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Load tags and relations omitted by My Publications, up to 50 keys per request."""
    keys = [item["data"]["key"] for item in publications]
    detailed: dict[str, dict[str, Any]] = {}
    for batch in batched(keys, 50, strict=False):
        zt.add_parameters(itemKey=",".join(batch), format="json", include="data", limit=50, start=0)
        page = zt.items()
        if not isinstance(page, list) or any(
            not isinstance(item, dict) or not isinstance(item.get("data"), dict) for item in page
        ):
            raise RuntimeError("Unexpected Zotero item response")
        detailed.update((item["data"]["key"], item) for item in page)
        if set(batch) - detailed.keys():
            raise RuntimeError("Zotero item response omitted requested publications")
    return [detailed[key] for key in keys]


def parse_items(items: list[dict[str, Any]]) -> list[Publication]:
    """Parse Zotero items into Publications, filtering invalid ones.

    Related items are merged into a primary record's `artifacts` list: a
    preprint contributes its arXiv link, a video its recording link.
    """
    publications, relations = _parse_publications(items)
    public_ids = {pub.id for pub in publications}
    for pub in publications:
        pub.related_ids = [key for key in pub.related_ids if key in public_ids]
    merged = merge_preprints(publications, relations)
    return merge_event_artifacts(merged, relations)


def _parse_publications(
    items: list[dict[str, Any]],
) -> tuple[list[Publication], dict[str, list[str]]]:
    """Parse items into Publications plus their Related Item keys, logging skips."""
    publications: list[Publication] = []
    relations: dict[str, list[str]] = {}
    skipped = Counter[str]()
    for item in items:
        data = item.get("data", item)
        pub = _parse_or_skip(data, skipped)
        if pub is None:
            continue
        publications.append(pub)
        if pub.related_ids:
            relations[pub.id] = pub.related_ids

    log.info(f"Parsed {len(publications)}/{len(items)} items")
    if skipped:
        log.warning(f"Total skipped: {skipped['attachments']} attachments, {skipped['no date']} no date")
    return publications, relations


def _parse_or_skip(data: dict[str, Any], skipped: Counter[str]) -> Publication | None:
    """Parse one item, or log and count in `skipped` why it was dropped."""
    item_type = data.get("itemType", "")
    title = data.get("title", "unknown")
    if item_type in SKIP_TYPES:
        log.warning(f"Skipped {item_type}: {title}")
        skipped["attachments"] += 1
        return None

    pub = parse_item(data)
    if pub is None:
        log.warning(f"Skipped (no date): {title}")
        skipped["no date"] += 1
    return pub


@click.command()
@click.option("-o", "--output", type=click.Path(), help="Output JSON file path")
@click.option("--dry-run", is_flag=True, help="Fetch and parse but don't save")
def main(output: str | None, dry_run: bool) -> None:
    """Fetch publications from Zotero and save to JSON."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    config = ZoteroFetcherConfig.from_env()
    items = fetch_from_zotero(config)
    publications = parse_items(items)
    resolve_short_dois(publications)
    enrich_author_orcids(publications)

    if dry_run:
        log.info("Dry run - not saving")
        for pub in publications[:5]:
            print(f"  {pub.year}: {pub.title[:50]}...")
        return

    output_path = Path(output) if output else get_static_data_dir() / "publications.json"
    PublicationsData(publications=publications).save(output_path)
    log.info(f"Saved to {output_path}")


if __name__ == "__main__":
    main()
