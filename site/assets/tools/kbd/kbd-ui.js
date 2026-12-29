import { detectLayout } from "./kbd.js";
import { createKeyboardView } from "./keyboard-view.js";
import { createTextEditor } from "./text-editor.js";
import { bindLayoutSelector } from "./layout-selector.js";

function initializeKeyboard() {
  const fields = [...document.querySelectorAll(".kbd textarea")];
  const buttons = [...document.querySelectorAll("#kbd-layout button")];
  const keyboard = createKeyboardView(document.querySelector(".keyboard"));
  const updateEditorLayout = createTextEditor(fields, keyboard.highlight);
  const initialLayout = detectLayout(navigator.userAgentData?.platform || navigator.platform);

  bindLayoutSelector(buttons, initialLayout, (layout) => {
    keyboard.render(layout.keys);
    updateEditorLayout(layout);
  });
}

initializeKeyboard();
