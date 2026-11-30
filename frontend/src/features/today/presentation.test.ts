import { describe, expect, test } from "vitest";
import { number, duration, localDate, rangeStart, selected, observation, sleepMinutes } from "./presentation";
import type { DateEntryDTO, DomainDayDTO } from "../../types/api.generated";

describe("display-only transforms", () => {
  test("null never turns into a score or duration zero", () => { expect(number(null)).toBe("—"); expect(duration(null)).toBe("—"); expect(number(0)).toBe("0"); });
  test("calendar date is not shifted by the computer timezone", () => { expect(localDate("2026-07-01")).toContain("1 липня"); expect(rangeStart("2026-07-01", 7, "2026-07-01")).toBe("2026-07-01"); });
  test("only the explicit server-selected revision can be displayed", () => {
    const day = { selected: { vital: "chosen" }, records: [{ calculation_id: "other", value: 99 }, { calculation_id: "chosen", value: null }] } as unknown as DateEntryDTO;
    expect(selected(day, "vital")?.value).toBeNull(); expect(selected({ ...day, selected: {} }, "vital")).toBeNull();
  });
  test("multiple observations are not silently averaged or chosen by array order", () => {
    const day = { measurements: [{ metric: "hrv_sdnn", value: 23, quality: "complete" }, { metric: "hrv_sdnn", value: 52, quality: "complete" }], sleep: [] } as unknown as DomainDayDTO;
    expect(observation(day, "hrv_sdnn")).toBeNull(); expect(sleepMinutes(day)).toBeNull();
  });
});
