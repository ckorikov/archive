# Archive

Static archive of scientific publications and teaching materials — [korikov.cc](https://korikov.cc).
Content is generated from a Zotero library; the repository holds only the pipeline, theme, and config.

## Pipeline

- **fetch** — pull items from the Zotero API into `site/static/data/publications.json`, resolve short DOI aliases and enrich author ORCIDs from Crossref
- **validate** — check the data against the Pydantic schema + editorial rules
- **generate** — render Hugo content (`site/content/`) from `publications.json` + `archive.yaml`
- **Hugo** — build the static site into `public/`

Source of truth is `archive.yaml` (about, contacts, groups, sections) + the Zotero library. Generated content under `site/content/` is **not** committed.

## Scientific metadata

The public JSON catalog includes DOI (and original short DOI), arXiv identifiers,
abstracts, journal and proceedings details, rights, licenses, author ORCIDs and
related publication identifiers. Bibliographic fields and abstracts come from
Zotero. Author ORCIDs are supplemented from Crossref for unique matching names
on the same DOI; short DOI aliases are resolved through the DOI Foundation.
Both services are best-effort. Missing fields and unknown open-access status
are represented by `null`. An openly accessible preprint does not imply that
its published version is openly accessible. The `artifacts` array preserves
source record IDs and identifiers for merged related records.

## Schema.org

The generator (`tools/build_schema.py`) builds page-specific JSON-LD from the
same publication and course records used for HTML. The Hugo theme emits shared
`Person` and `WebSite` identities, a `ProfilePage` for About, `CollectionPage`
and `ItemList` for archive sections, and linked `Course` and `LearningResource`
entities on course pages. Scientific works and software have their own types.
Stable publication IDs point to HTML anchors, and the catalog is described as
a `Dataset` with a JSON download. Author aliases in `archive.yaml` link known
name variants to the same profile. Full abstracts remain in the linked catalog.
HTML contains a compact JSON-LD graph, and each page links to its detailed
`schema.jsonld` representation using `rel="alternate"` and
`type="application/ld+json"`. The external graph
is fetched only by clients that request it. The inline teaching index lists
courses; lecture metadata is available in the detailed JSON-LD and individual
course pages. GitHub Pages serves static resources without configurable HTTP
Link headers, so the HTML link permits explicit discovery while the embedded
graph remains available to crawlers that only process the page itself.

## Agent-readable Markdown

`tools/build_markdown.py` generates the `/llms.txt` index according to the
[llms.txt v2.1 proposal](https://llmstxt.org/), together with clean Markdown
representations at `index.md` in each page directory. The index lists the
profile, publication sections, courses, data exports and external profiles.
Every HTML page advertises its Markdown representation using `rel="alternate"`
and the site index using `rel="describedby"`. These files are fetched on demand.

## RSS feeds

`tools/build_rss.py` generates RSS 2.0 from the publication catalog. The root
feed contains every publication and the course summaries. Topic feeds use the
same filters as their HTML sections, and teaching and individual course feeds
include lecture materials. Each item includes a stable GUID, source link,
authors, tags and available citation metadata. Complete dates are emitted as
RSS `pubDate`; partial dates retain their original precision via `dc:date`.

## CI

Two GitHub Actions workflows:

- **`deploy.yml`** — on push to `master`, manual dispatch, or a Zotero change. Runs `make lint`, then `make fetch && make deploy` (validate → generate → Hugo), and publishes to Pages.
- **`check.yml`** — daily cron (09:00 UTC). Hashes the Zotero library via `check_zotero.py`; on a changed hash it triggers `deploy.yml`. Keeps the site in sync without committing data.

Unit tests (`make test`, pytest) run locally — the visual/smoke suite needs a live `hugo server`, so it is not part of CI.

## Commands

```sh
make serve     # local dev server with auto-rebuild
make lint      # ruff + yamllint + djlint
make test      # pytest (requires a running hugo server)
make fetch     # refresh publications.json from Zotero
make deploy    # clean build into public/
```

## Credentials

Get an API key at <https://www.zotero.org/settings/keys>. The library ID is the numeric part of your Zotero profile URL.

- **Development:** `.env` in the project root (gitignored):

  ```
  ZOTERO_API_KEY=<your_api_key>
  ZOTERO_LIBRARY_ID=<your_library_id>
  ```

- **Production:** `ZOTERO_API_KEY` and `ZOTERO_LIBRARY_ID` repository secrets (Settings → Secrets and variables → Actions).
