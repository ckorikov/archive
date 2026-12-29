import { ROW_LENGTHS } from "./profiles.js";

const PUNCTUATION_CODES = new Map(
  Object.entries({
    "`": "Backquote",
    "§": "Backquote",
    "-": "Minus",
    "=": "Equal",
    "[": "BracketLeft",
    "]": "BracketRight",
    "\\": "Backslash",
    ";": "Semicolon",
    "'": "Quote",
    ",": "Comma",
    ".": "Period",
    "/": "Slash",
  }),
);
const codeOfCap = (cap) =>
  PUNCTUATION_CODES.get(cap) ??
  (/\d/.test(cap) ? `Digit${cap}` : `Key${cap.toUpperCase()}`);

/** Splits base caps into the four rows; ISO's extra key cap is left over. */
const splitRows = (baseCaps) => {
  const rows = [];
  let offset = 0;
  for (const length of ROW_LENGTHS) {
    rows.push(baseCaps.slice(offset, offset + length));
    offset += length;
  }
  return [...rows, baseCaps.slice(offset)];
};

const physicalKey = (code, en, { x, y, width = 1 }) =>
  ({ code, en, x, y, width, height: 1 });

const keyRow = (caps, x, y) =>
  Array.from(caps, (cap, index) => physicalKey(codeOfCap(cap), cap, { x: x + index, y }));

function createBackslashKey(cap, isIso, isApple) {
  const position = isIso
    ? { x: 12.75, y: 2 }
    : { x: 13.5, y: 1, width: isApple ? 1 : 1.5 };
  return physicalKey("Backslash", cap, position);
}

function createSpaceKey(isApple) {
  const position = isApple
    ? { x: 4.25, y: 4, width: 5 }
    : { x: 3.75, y: 4, width: 6.25 };
  return physicalKey("Space", null, position);
}

/**
 * Main block without modifiers; ISO adds the key left of Z and moves Backslash.
 * That key types the chars left after the rows (Apple) or Backslash's chars (PC).
 * Apple keyboards are compact: ANSI Backslash is a regular 1u key, and Space starts
 * after fn, control, option (1u) and command (1.25u) instead of PC's 3 × 1.25u.
 */
export const buildKeys = (baseCaps, isIso, isApple) => {
  const [digits, top, home, bottom, isoExtra] = splitRows(baseCaps);
  const backslash = top.at(-1);
  const keys = [
    ...keyRow(digits, 0, 0),
    ...keyRow(top.slice(0, -1), 1.5, 1),
    ...keyRow(home, 1.75, 2),
    createBackslashKey(backslash, isIso, isApple),
  ];
  if (isIso) keys.push(physicalKey("IntlBackslash", isoExtra || backslash, { x: 1.25, y: 3 }));
  keys.push(...keyRow(bottom, 2.25, 3), createSpaceKey(isApple));
  return keys;
};
