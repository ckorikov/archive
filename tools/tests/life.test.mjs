import { test } from "node:test";
import assert from "node:assert/strict";
import { lifeWeeks, today } from "../../site/extra/tools/life/life.js";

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

test("invalid or reversed dates are rejected", () => {
  assert.throws(() => lifeWeeks("2023-02-29", "2024-01-01"), RangeError);
  assert.throws(() => lifeWeeks("2024-01-01", "2024-04-31"), RangeError);
  assert.throws(() => lifeWeeks("2024-01-01", "2023-12-31"), RangeError);
  assert.throws(() => lifeWeeks("", "2024-01-01"), RangeError);
});

test("today uses the local calendar date", () => {
  assert.equal(today(new Date(2024, 0, 2, 23, 30)), "2024-01-02");
});
