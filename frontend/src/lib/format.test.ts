import { describe, expect, it } from "vitest";
import { addDaysToIsoDate, todayIsoDate } from "./format";

describe("date helpers", () => {
  it("uses the local calendar date for today", () => {
    const now = new Date();
    const expected = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
    expect(todayIsoDate()).toBe(expected);
  });

  it("adds days across month and year boundaries", () => {
    expect(addDaysToIsoDate("2026-12-25", 10)).toBe("2027-01-04");
    expect(addDaysToIsoDate("2024-02-20", 10)).toBe("2024-03-01");
  });

  it("returns an empty date for invalid inputs", () => {
    expect(addDaysToIsoDate("", 10)).toBe("");
    expect(addDaysToIsoDate("2026-02-30", 10)).toBe("");
    expect(addDaysToIsoDate("2026-01-01", 1.5)).toBe("");
  });
});
