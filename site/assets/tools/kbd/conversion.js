const charMap = (from, to) => new Map([...from].map((char, index) => [char, to[index]]));
const mapChars = (transform) => (text) => Array.from(text, transform).join("");

// Mac browsers on ISO keyboards may swap these codes; the typed glyph decides.
const SWAPPABLE_CODES = ["Backquote", "IntlBackslash"];

/** One alphabet of a layout: its chars, conversion to the other one, and key caps. */
const createAlphabet = (chars, otherChars, caps) => {
  const own = new Set(chars);
  const foreign = new Set(otherChars);
  const converted = charMap(chars, otherChars);
  const capByChar = charMap(chars, caps);
  return {
    chars,
    convert: mapChars((char) => converted.get(char) ?? char),
    keepOwn: mapChars((char) => (foreign.has(char) && !own.has(char) ? "" : char)),
    keyOf: (char) => capByChar.get(char) ?? null,
  };
};

export const createAlphabets = (en, ru) => {
  // Both levels follow the base caps, so every char maps to its key cap.
  const caps = en[0].repeat(2);
  const enChars = en.join("");
  const ruChars = ru.join("");
  return {
    en: createAlphabet(enChars, ruChars, caps),
    ru: createAlphabet(ruChars, enChars, caps),
  };
};

export const createPressedCodeResolver = (capOf, alphabets, maySwapCodes) => {
  if (!maySwapCodes) return ({ code }) => code;
  const swappableCodeByCap = new Map(
    SWAPPABLE_CODES.map((code) => [capOf(code), code]),
  );
  return ({ key, code }) => {
    if (!SWAPPABLE_CODES.includes(code)) return code;
    for (const alphabet of Object.values(alphabets)) {
      const resolved = swappableCodeByCap.get(alphabet.keyOf(key));
      if (resolved) return resolved;
    }
    return code;
  };
};
