const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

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
  end.setUTCFullYear(end.getUTCFullYear() + 100);
  const elapsed = Math.floor((current - start) / WEEK_MS);
  const total = Math.max(Math.ceil((end - start) / WEEK_MS), elapsed + 1);
  return { elapsed, total, remaining: total - elapsed - 1 };
}
