import { test } from "node:test";
import assert from "node:assert/strict";
import { renderLifeCalendar } from "../../site/extra/tools/life/life.js";

function createCalendarFixture(t, initialDate) {
  t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: initialDate });
  const originalDocument = globalThis.document;
  const originalWindow = globalThis.window;
  const document = Object.assign(new EventTarget(), {
    hidden: false,
    createDocumentFragment() {
      return {
        children: [],
        append(node) { this.children.push(node); },
      };
    },
    createElement() {
      const node = { className: "" };
      node.classList = {
        add(name) { node.className += " " + name; },
      };
      return node;
    },
  });
  const window = new EventTarget();
  globalThis.document = document;
  globalThis.window = window;
  t.after(() => {
    if (originalDocument === undefined) delete globalThis.document;
    else globalThis.document = originalDocument;
    if (originalWindow === undefined) delete globalThis.window;
    else globalThis.window = originalWindow;
  });

  const grid = {
    children: [],
    replaceChildren(fragment) { this.children = fragment?.children ?? []; },
    setAttribute() {},
    removeAttribute() {},
  };
  const status = { textContent: "" };
  return { document, window, grid, status };
}

test("local midnight extends the calendar and preserves the same-week grid", (t) => {
  const { document, window, grid, status } = createCalendarFixture(
    t, new Date(2090, 2, 25, 23, 59),
  );
  renderLifeCalendar(grid, status, "");
  assert.equal(grid.children.length, 5218);
  assert.equal(grid.children.at(-1).className, "life-week is-current");

  t.mock.timers.tick(59_999);
  assert.equal(grid.children.length, 5218);
  t.mock.timers.tick(1);
  assert.equal(grid.children.length, 5219);
  assert.equal(grid.children.at(-2).className, "life-week is-past");
  assert.equal(grid.children.at(-1).className, "life-week is-current");

  const sameWeek = grid.children;
  t.mock.timers.setTime(new Date(2090, 2, 27).getTime());
  window.dispatchEvent(new Event("focus"));
  assert.equal(grid.children, sameWeek);

  t.mock.timers.setTime(new Date(2090, 3, 9).getTime());
  document.dispatchEvent(new Event("visibilitychange"));
  assert.equal(grid.children.length, 5221);
  assert.equal(grid.children.at(-1).className, "life-week is-current");
});

test("an explicit current date stays fixed after midnight and resume", (t) => {
  const { document, window, grid, status } = createCalendarFixture(
    t, new Date(2090, 2, 25, 23, 59),
  );
  renderLifeCalendar(grid, status, "?current=2090-03-25");
  const original = grid.children;
  t.mock.timers.tick(61_000);
  window.dispatchEvent(new Event("focus"));
  document.dispatchEvent(new Event("visibilitychange"));
  assert.equal(grid.children, original);
  assert.equal(grid.children.length, 5218);
  assert.equal(grid.children.at(-1).className, "life-week is-current");
});
