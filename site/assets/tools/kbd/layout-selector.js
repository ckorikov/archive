import { LAYOUTS, layoutId } from "./kbd.js";

function updateChoiceButtons(buttons, layout) {
  for (const button of buttons) {
    const { choice, value } = button.dataset;
    button.setAttribute("aria-pressed", String(layout[choice] === value));
  }
}

function layoutWithChoice(layout, { choice, value }) {
  const selection = {
    platform: layout.platform,
    geometry: layout.geometry,
    [choice]: value,
  };
  return LAYOUTS[layoutId(selection.platform, selection.geometry)];
}

export function bindLayoutSelector(buttons, initialLayout, onChange) {
  let layout;

  function selectLayout(nextLayout) {
    layout = nextLayout;
    updateChoiceButtons(buttons, layout);
    onChange(layout);
  }

  for (const button of buttons) {
    button.addEventListener("click", () => {
      selectLayout(layoutWithChoice(layout, button.dataset));
    });
  }
  selectLayout(initialLayout);
}
