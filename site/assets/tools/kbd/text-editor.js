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

export function createTextEditor(fields, highlightKey) {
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
