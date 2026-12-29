const PRESS_HIGHLIGHT_MS = 150;

function createKeyLabel(className, text) {
  const label = document.createElement("span");
  label.className = className;
  label.textContent = text;
  return label;
}

function createKeyElement({ code, x, y, width, height, en, ru }) {
  const key = document.createElement("span");
  key.className = "key";
  key.dataset.code = code;
  for (const [name, value] of Object.entries({ x, y, w: width, h: height })) {
    key.style.setProperty(`--${name}`, value);
  }
  if (!en) return key;
  key.append(createKeyLabel("key__en", en.toUpperCase()));
  if (ru !== en) key.append(createKeyLabel("key__ru", ru));
  return key;
}

function renderKeyboard(board, entries, keys) {
  for (const entry of entries.values()) clearTimeout(entry.timer);
  entries.clear();
  const elements = keys.map((key) => {
    const element = createKeyElement(key);
    entries.set(key.code, { element });
    return element;
  });
  board.replaceChildren(...elements);
}

function highlightKey(entry) {
  if (!entry) return;
  clearTimeout(entry.timer);
  entry.element.classList.add("is-pressed");
  entry.timer = setTimeout(
    () => entry.element.classList.remove("is-pressed"),
    PRESS_HIGHLIGHT_MS,
  );
}

export function createKeyboardView(board) {
  const entries = new Map();
  return {
    render: (keys) => renderKeyboard(board, entries, keys),
    highlight: (code) => highlightKey(entries.get(code)),
  };
}
