import { describe, expect, it } from "vitest";
import { formatMoney, formatNumber, formatSigned, formatDate, todayIso } from "./format";

describe("formatting", () => {
  it("uses Indian digit grouping and the rupee symbol", () => {
    expect(formatNumber(1234567)).toBe("12,34,567");
    expect(formatMoney(29554)).toBe("₹29,554");
    expect(formatMoney(250000, "INR", true)).toBe("₹2.5 L");
    expect(formatMoney(12, "USD")).toBe("$12");
  });

  it("shows signed differences with a real minus sign", () => {
    expect(formatSigned(-90)).toBe("−90");
    expect(formatSigned(5)).toBe("+5");
    expect(formatSigned(0)).toBe("0");
  });

  it("formats ISO dates without shifting the day", () => {
    expect(formatDate("2026-11-30")).toBe("30 Nov 2026");
    expect(todayIso()).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });
});
