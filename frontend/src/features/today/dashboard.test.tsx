import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { vi, beforeEach, test, expect } from "vitest";
import { TodayDashboard } from "./dashboard";
import { api } from "../../services/api";
import profiles from "../../../tests/fixtures/profiles.json";
import available from "../../../tests/fixtures/available.json";
import unavailable from "../../../tests/fixtures/unavailable.json";
import reduced from "../../../tests/fixtures/reduced.json";
import missingStages from "../../../tests/fixtures/missing-stages.json";
import missingHrv from "../../../tests/fixtures/missing-hrv.json";
import scores from "../../../tests/fixtures/scores.json";
import heart from "../../../tests/fixtures/heart.json";
import sleep from "../../../tests/fixtures/sleep.json";
import type { DashboardDTO, ProfilesDTO, ScoresDTO, DomainDTO } from "../../types/api.generated";
vi.mock("../../services/api", async importOriginal => ({ ...await importOriginal<typeof import("../../services/api")>(), api: { profiles: vi.fn(), dashboard: vi.fn(), scores: vi.fn(), domain: vi.fn() } }));
vi.mock("../../components/trend-chart", () => ({ TrendChart: ({ title }: { title: string }) => <div>{title}</div> }));
beforeEach(() => {
  vi.resetAllMocks(); localStorage.clear();
  vi.mocked(api.profiles).mockResolvedValue(profiles as ProfilesDTO);
  vi.mocked(api.dashboard).mockResolvedValue(available as DashboardDTO);
  vi.mocked(api.scores).mockResolvedValue(scores as ScoresDTO);
  vi.mocked(api.domain).mockImplementation(async (_id, kind) => (kind === "heart" ? heart : sleep) as DomainDTO);
});
test.each([
  ["available", available], ["unavailable", unavailable], ["reduced", reduced], ["missing stages", missingStages], ["missing HRV", missingHrv],
])("renders actual API fixture: %s without fabricating values", async (_name, fixture) => {
  vi.mocked(api.dashboard).mockResolvedValue(fixture as DashboardDTO);
  render(<TodayDashboard />);
  await screen.findByTestId("vital-value");
  const score = fixture.scores.records.find(record => record.calculation_id === fixture.scores.selected.vital);
  expect(screen.getByTestId("vital-value")).toHaveTextContent(score?.status === "available" ? new Intl.NumberFormat("uk-UA", { maximumFractionDigits: 0 }).format(score.value!) : "—");
  expect(screen.getByTestId("synthetic-label")).toHaveTextContent("SYNTHETIC DATA — DEVELOPMENT MODE");
  expect(screen.getByRole("heading", { name: "VITAL Score" })).toBeVisible();
});
test("loading remains free of stale score values", async () => {
  vi.mocked(api.dashboard).mockReturnValue(new Promise(() => {}));
  render(<TodayDashboard />);
  expect(await screen.findByRole("status")).toBeVisible();
  expect(screen.queryByTestId("vital-value")).not.toBeInTheDocument();
});
test("empty history is not a zero score", async () => {
  const empty = structuredClone(available) as DashboardDTO;
  empty.scores.records = []; empty.scores.selected = { vital: null, recovery: null }; empty.scores.state = "no_persisted_result";
  vi.mocked(api.dashboard).mockResolvedValue(empty);
  render(<TodayDashboard />);
  expect(await screen.findByTestId("vital-value")).toHaveTextContent("—");
  expect(screen.getByText(/За цю дату немає збереженого розрахунку/)).toBeVisible();
});
test("date and profile changes use API and persist only the profile ID", async () => {
  render(<TodayDashboard />); await screen.findByTestId("vital-value");
  fireEvent.change(screen.getByLabelText("Дата профілю"), { target: { value: "2026-08-13" } });
  await waitFor(() => expect(api.dashboard).toHaveBeenLastCalledWith(profiles.profiles[0].id, "2026-08-13", expect.any(AbortSignal)));
  fireEvent.change(screen.getByLabelText("Синтетичний профіль"), { target: { value: profiles.profiles[1].id } });
  await waitFor(() => expect(api.dashboard).toHaveBeenLastCalledWith(profiles.profiles[1].id, profiles.profiles[1].last_date, expect.any(AbortSignal)));
  expect(localStorage.getItem("vitalis.selected-profile.v1")).toBe(profiles.profiles[1].id);
});
