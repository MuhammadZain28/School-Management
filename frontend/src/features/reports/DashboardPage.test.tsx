import { describe, expect, it } from "vitest";
import { formatCollectionMonth } from "./DashboardPage";

describe("formatCollectionMonth", () => {
  it("formats collection periods as month labels for the chart axis", () => {
    expect(formatCollectionMonth("2026-04")).toBe("Apr 2026");
    expect(formatCollectionMonth("2027-03")).toBe("Mar 2027");
  });

  it("preserves invalid periods instead of displaying a guessed date", () => {
    expect(formatCollectionMonth("not-a-month")).toBe("not-a-month");
    expect(formatCollectionMonth("2026-13")).toBe("2026-13");
  });
});
