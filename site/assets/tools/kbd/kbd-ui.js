import { LAYOUTS, detectLayout, layoutId } from "./kbd.js";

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

function createKeyboardView(board) {
  const entries = new Map();

  function render(keys) {
    for (const entry of entries.values()) clearTimeout(entry.timer);
    entries.clear();
    const elements = keys.map((key) => {
      const element = createKeyElement(key);
      entries.set(key.code, { element });
      return element;
    });
    board.replaceChildren(...elements);
  }

  function highlight(code) {
    const entry = entries.get(code);
    if (!entry) return;
    clearTimeout(entry.timer);
    entry.element.classList.add("is-pressed");
    entry.timer = setTimeout(
      () => entry.element.classList.remove("is-pressed"),
      PRESS_HIGHLIGHT_MS,
    );
  }
  return { render, highlight };
}

function otherField(fields, source) {
  return fields.find((field) => field !== source);
}

function syncTextFields(source, target, alphabet) {
  const clean = alphabet.keepOwn(source.value);
  if (clean !== source.value) {
    const caret = alphabet.keepOwn(source.value.slice(0, source.selectionEnd)).length;
    source.value = clean;
    source.setSelectionRange(caret, caret);
  }
  target.value = alphabet.convert(clean);
}

function synchronizeFieldHeights(fields) {
  const observer = new ResizeObserver((entries) => {
    for (const { target } of entries) {
      const other = otherField(fields, target);
      if (other.offsetHeight !== target.offsetHeight) {
        other.style.height = `${target.offsetHeight}px`;
      }
    }
  });
  for (const field of fields) observer.observe(field);
}

function createTextEditor(fields, highlightKey) {
  let activeField = fields[0];
  let layout;

  function synchronize() {
    const alphabet = layout[activeField.dataset.alphabet];
    syncTextFields(activeField, otherField(fields, activeField), alphabet);
  }

  for (const field of fields) {
    field.addEventListener("keydown", (event) => highlightKey(layout.pressedCode(event)));
    field.addEventListener("input", () => {
      activeField = field;
      synchronize();
    });
  }
  synchronizeFieldHeights(fields);

  return function updateLayout(nextLayout) {
    layout = nextLayout;
    synchronize();
  };
}

function updateChoiceButtons(buttons, layout) {
  for (const button of buttons) {
    const { choice, value } = button.dataset;
    button.setAttribute("aria-pressed", String(layout[choice] === value));
  }
}

function initializeKeyboard() {
  const fields = [...document.querySelectorAll(".kbd textarea")];
  const buttons = [...document.querySelectorAll("#kbd-layout button")];
  const keyboard = createKeyboardView(document.querySelector(".keyboard"));
  const updateEditorLayout = createTextEditor(fields, keyboard.highlight);
  let layout = detectLayout(navigator.userAgentData?.platform || navigator.platform);

  function selectLayout({ platform, geometry }) {
    layout = LAYOUTS[layoutId(platform, geometry)];
    updateChoiceButtons(buttons, layout);
    keyboard.render(layout.keys);
    updateEditorLayout(layout);
  }

  for (const button of buttons) {
    button.addEventListener("click", () => {
      const { choice, value } = button.dataset;
      const { platform, geometry } = layout;
      selectLayout({ platform, geometry, [choice]: value });
    });
  }
  selectLayout(layout);
}

initializeKeyboard();
