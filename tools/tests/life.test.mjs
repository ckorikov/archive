import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { lifeWeeks, today } from "../../site/extra/tools/life/life.js";

// Use Gregorian calendar arithmetic independent of Date and milliseconds.
function* calendarDates(year, month, day) {
  while (true) {
    const date = [year, month, day]
      .map((part, index) => String(part).padStart(index === 0 ? 4 : 2, "0"))
      .join("-");
    yield date;
    const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
    const monthDays = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
    if (++day > monthDays[month - 1]) {
      day = 1;
      if (++month > 12) {
        month = 1;
        year++;
      }
    }
  }
}

test("first week starts on the start date", () => {
  const first = lifeWeeks("2000-01-01", "2000-01-01");
  assert.equal(first.elapsed, 0);
  assert.equal(first.total, 5218);
  assert.equal(first.remaining, 5217);
  assert.equal(lifeWeeks("2000-01-01", "2000-01-07").elapsed, 0);
  assert.equal(lifeWeeks("2000-01-01", "2000-01-08").elapsed, 1);
});

test("leap days and daylight-saving boundaries count calendar days", () => {
  assert.equal(lifeWeeks("2024-02-29", "2024-03-07").elapsed, 1);
  assert.equal(lifeWeeks("2024-03-09", "2024-03-16").elapsed, 1);
  assert.equal(lifeWeeks("2024-11-02", "2024-11-09").elapsed, 1);
  assert.equal(lifeWeeks("2024-02-29", "2024-02-29").total, 5218);
});

test("life beyond 100 years still includes the current week", () => {
  const weeks = lifeWeeks("1900-01-01", "2025-01-01");
  assert.equal(weeks.total, weeks.elapsed + 1);
  assert.equal(weeks.remaining, 0);
});

test("default birthday rounds down until the next Sunday", () => {
  const start = "1990-03-25";
  for (const current of ["2026-12-27", "2026-12-29", "2027-01-02"]) {
    assert.deepEqual(lifeWeeks(start, current), {
      elapsed: 1918, total: 5218, remaining: 3299,
    });
  }
  assert.deepEqual(lifeWeeks(start, "2027-01-03"), {
    elapsed: 1919, total: 5218, remaining: 3298,
  });
  assert.deepEqual(lifeWeeks(start, "2090-03-25"), {
    elapsed: 5217, total: 5218, remaining: 0,
  });
  assert.deepEqual(lifeWeeks(start, "2090-03-26"), {
    elapsed: 5218, total: 5219, remaining: 0,
  });
});

for (const start of ["1899-12-31", "1990-03-25", "2000-02-29", "2096-02-29"]) {
  test(`every calendar day across 100 years starting ${start}`, () => {
    const dates = calendarDates(...start.split("-").map(Number));
    let elapsed = 0;
    // 36,540 days pass the 100-year horizon, including its final partial week.
    for (let day = 0; day < 36540; day++) {
      const current = dates.next().value;
      const total = Math.max(5218, elapsed + 1);
      assert.deepEqual(lifeWeeks(start, current), {
        elapsed, total, remaining: total - elapsed - 1,
      }, `${start} → ${current}`);
      if (day % 7 === 6) elapsed++;
    }
  });
}

test("week boundaries remain exact across the full four-digit year range", () => {
  const start = "0001-01-01";
  assert.equal(lifeWeeks(start, "9999-12-26").elapsed, 521721);
  assert.equal(lifeWeeks(start, "9999-12-27").elapsed, 521722);
  assert.deepEqual(lifeWeeks(start, "9999-12-31"), {
    elapsed: 521722, total: 521723, remaining: 0,
  });
});

test("invalid or reversed dates are rejected", () => {
  assert.throws(() => lifeWeeks("2023-02-29", "2024-01-01"), RangeError);
  assert.throws(() => lifeWeeks("2024-01-01", "2024-04-31"), RangeError);
  assert.throws(() => lifeWeeks("2024-01-01", "2023-12-31"), RangeError);
  assert.throws(() => lifeWeeks("", "2024-01-01"), RangeError);
  assert.throws(() => lifeWeeks("2024-2-29", "2024-03-01"), RangeError);
  assert.throws(() => lifeWeeks("2024-02-29T00:00:00Z", "2024-03-01"), RangeError);
});

test("today uses the local calendar date", () => {
  assert.equal(today(new Date(2024, 0, 2, 23, 30)), "2024-01-02");
});

test("local today differs by timezone but calendar-week arithmetic does not", () => {
  const moduleUrl = new URL("../../site/extra/tools/life/life.js", import.meta.url);
  const script = `
    import { lifeWeeks, today } from ${JSON.stringify(moduleUrl.href)};
    console.log(JSON.stringify({
      morning: today(new Date("2026-12-29T00:30:00Z")),
      evening: today(new Date("2026-12-29T23:30:00Z")),
      spring: lifeWeeks("2024-03-09", "2024-03-16").elapsed,
      autumn: lifeWeeks("2024-11-02", "2024-11-09").elapsed,
      skippedDay: lifeWeeks("2011-12-27", "2012-01-03").elapsed,
    }));
  `;
  for (const [TZ, morning, evening] of [
    ["America/New_York", "2026-12-28", "2026-12-29"],
    ["Pacific/Kiritimati", "2026-12-29", "2026-12-30"],
    ["Asia/Kathmandu", "2026-12-29", "2026-12-30"],
    ["Pacific/Apia", "2026-12-29", "2026-12-30"],
    ["UTC", "2026-12-29", "2026-12-29"],
  ]) {
    const result = execFileSync(process.execPath, ["--input-type=module", "-e", script], {
      env: { ...process.env, TZ },
      encoding: "utf8",
    });
    assert.deepEqual(JSON.parse(result), {
      morning, evening, spring: 1, autumn: 1, skippedDay: 1,
    }, TZ);
  }
});
