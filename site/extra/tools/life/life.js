const WEEK_MS = 7 * 24 * 60 * 60 * 1000;
const MINIMUM_YEARS = 100;
const DEFAULT_START_DATE = "1990-03-25";

export function today(date = new Date()) {
  const year = String(date.getFullYear()).padStart(4, "0");
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function parseDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
  const date = new Date(value + "T00:00:00Z");
  if (Number.isNaN(date.getTime()) || date.toISOString().slice(0, 10) !== value)
    return null;
  return date;
}

export function lifeWeeks(startValue, currentValue) {
  const start = parseDate(startValue);
  const current = parseDate(currentValue);
  if (!start || !current)
    throw new RangeError("Enter valid dates in YYYY-MM-DD format.");
  if (current < start)
    throw new RangeError("Current date must be on or after the start date.");

  // Count consecutive seven-day intervals in UTC to avoid daylight-saving shifts.
  const end = new Date(start);
  end.setUTCFullYear(end.getUTCFullYear() + MINIMUM_YEARS);
  const elapsed = Math.floor((current - start) / WEEK_MS);
  const total = Math.max(Math.ceil((end - start) / WEEK_MS), elapsed + 1);
  return { elapsed, total, remaining: total - elapsed - 1 };
}

function renderWeeks(grid, { elapsed, total, remaining }) {
  const weeks = document.createDocumentFragment();
  for (let index = 0; index < total; index++) {
    const week = document.createElement("span");
    week.className = "life-week";
    if (index < elapsed) week.classList.add("is-past");
    else if (index === elapsed) week.classList.add("is-current");
    weeks.append(week);
  }
  grid.replaceChildren(weeks);
  grid.setAttribute(
    "aria-label",
    `Life in weeks: ${elapsed} completed, ${remaining} ahead, current week ${elapsed + 1}.`,
  );
  grid.removeAttribute("aria-hidden");
}

export function renderLifeCalendar(grid, status, search) {
  const params = new URLSearchParams(search);
  const start = params.get("start") ?? DEFAULT_START_DATE;
  const current = params.get("current") ?? today();

  let calendar;
  try {
    calendar = lifeWeeks(start, current);
  } catch (error) {
    status.textContent = error.message;
    return;
  }
  renderWeeks(grid, calendar);
}
