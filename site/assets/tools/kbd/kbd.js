import { PROFILES } from "./profiles.js";
import { buildKeys } from "./geometry.js";
import { createAlphabets, createPressedCodeResolver } from "./conversion.js";

const createLayout = ({ platform, geometry, en, ru }) => {
  const isApple = platform === "macos";
  const isIso = geometry === "iso";
  const alphabets = createAlphabets(en, ru);
  const keys = buildKeys(en[0], isIso, isApple).map((key) => ({
    ...key,
    ru: key.en && alphabets.en.convert(key.en),
  }));
  const capByCode = new Map(keys.map((key) => [key.code, key.en]));
  const capOf = (code) => capByCode.get(code) ?? null;
  const pressedCode = createPressedCodeResolver(capOf, alphabets, isApple && isIso);
  const id = layoutId(platform, geometry);
  return { id, platform, geometry, keys, ...alphabets, capOf, pressedCode };
};

export const layoutId = (platform, geometry) => `${platform}-${geometry}`;

export const LAYOUTS = Object.fromEntries(
  PROFILES.map(createLayout).map((layout) => [layout.id, layout]),
);

/** Picks the layout for `navigator.platform`; macOS ISO when unknown. */
export const detectLayout = (platform = "") =>
  LAYOUTS[/^win/i.test(platform) ? "windows-ansi" : "macos-iso"];
