// Rows of the main block: base level, then Shift level, key for key.
const EN_ROWS = [
  "`1234567890-=",
  "qwertyuiop[]\\",
  "asdfghjkl;'",
  "zxcvbnm,./",
  "~!@#$%^&*()_+",
  "QWERTYUIOP{}|",
  'ASDFGHJKL:"',
  "ZXCVBNM<>?",
];
// Standard Russian layouts: https://unicode.org/cldr/charts/43/keyboards/layouts/ru.html
const RU_ROWS = {
  windows: [
    "ё1234567890-=",
    "йцукенгшщзхъ\\",
    "фывапролджэ",
    "ячсмитьбю.",
    'Ё!"№;%:?*()_+',
    "ЙЦУКЕНГШЩЗХЪ/",
    "ФЫВАПРОЛДЖЭ",
    "ЯЧСМИТЬБЮ,",
  ],
  mac: [
    "]1234567890-=",
    "йцукенгшщзхъё",
    "фывапролджэ",
    "ячсмитьбю/",
    '[!"№%:,.;()_+',
    "ЙЦУКЕНГШЩЗХЪЁ",
    "ФЫВАПРОЛДЖЭ",
    "ЯЧСМИТЬБЮ?",
  ],
};

/** Joins 8 rows into [base, shift] strings. */
const toLevels = (rows) => [rows.slice(0, 4).join(""), rows.slice(4).join("")];
const EN_US = toLevels(EN_ROWS);
const MAC_CHARS = { en: EN_US, ru: toLevels(RU_ROWS.mac) };
const WINDOWS_CHARS = { en: EN_US, ru: toLevels(RU_ROWS.windows) };

/** ISO puts a new key in place of the first one and moves that key's chars to the end. */
const toIso = (levels, newChars) =>
  levels.map((level, i) => newChars[i] + level.slice(1) + level[0]);

// PC ISO adds a key that repeats Backslash's chars, so only Apple ISO changes chars.
const APPLE_ISO_CHARS = {
  en: toIso(MAC_CHARS.en, "§±"),
  ru: toIso(MAC_CHARS.ru, "><"),
};

export const PROFILES = [
  { platform: "macos", geometry: "iso", ...APPLE_ISO_CHARS },
  { platform: "macos", geometry: "ansi", ...MAC_CHARS },
  { platform: "windows", geometry: "iso", ...WINDOWS_CHARS },
  { platform: "windows", geometry: "ansi", ...WINDOWS_CHARS },
];

export const ROW_LENGTHS = EN_ROWS.slice(0, 4).map((row) => row.length);
