import type { ComponentDTO, DateEntryDTO, DomainDayDTO, ScoreDTO } from "../../types/api.generated";

export function number(value: number | null | undefined, digits = 1): string {
  return value == null ? "—" : new Intl.NumberFormat("uk-UA", { maximumFractionDigits: digits }).format(value);
}
export function duration(minutes: number | null | undefined): string {
  if (minutes == null) return "—";
  const whole = Math.round(minutes);
  return `${Math.floor(whole / 60)} год ${whole % 60} хв`;
}
export function localDate(day: string, compact = false): string {
  return new Intl.DateTimeFormat("uk-UA", { day: "numeric", month: compact ? "short" : "long", ...(compact ? {} : { year: "numeric" }), timeZone: "UTC" }).format(new Date(`${day}T12:00:00Z`));
}
export function rangeStart(end: string, days: number, first: string): string {
  const calendar = new Date(`${end}T12:00:00Z`); calendar.setUTCDate(calendar.getUTCDate() - days + 1);
  return [calendar.toISOString().slice(0, 10), first].sort()[1];
}
export function selected(entry: DateEntryDTO, kind: "vital" | "recovery"): ScoreDTO | null {
  const id = entry.selected[kind];
  return entry.records.find(score => score.calculation_id === id) ?? null;
}
export function component(score: ScoreDTO | null, name: string): ComponentDTO | undefined {
  return score?.components.find(part => part.name === name);
}
export function observation(day: DomainDayDTO, metric: string): number | null {
  const records = day.measurements.filter(m => m.metric === metric && ["complete", "partial"].includes(m.quality));
  return records.length === 1 ? records[0].value : null;
}
export function sleepMinutes(day: DomainDayDTO): number | null {
  return day.sleep.length === 1 ? day.sleep[0].total_minutes : null;
}
const reasons: Record<string, string> = {
  approved_baseline_unavailable: "Затверджена особиста база ще недоступна",
  current_measurement_unavailable: "Немає потрібного вимірювання за цю дату",
  insufficient_timing_dates: "Недостатньо відомих дат сну для регулярності",
  three_lag_dates_required: "Потрібні відомі кроки за всі три попередні дні",
  insufficient_support: "Недостатня підтримка даними",
  reference_review_required: "Особиста база потребує перегляду",
  reference_inputs_changed: "Вхідні дані особистої бази змінилися",
  duplicate_or_invalid: "Дубльовані або невалідні дані джерела",
  missing_measurement: "Вимірювання відсутнє",
  missing_or_conflicting_total: "Підсумок відсутній або конфліктує",
  insufficient_component_completeness: "Немає мінімального набору компонентів",
  insufficient_total_support: "Недостатній сумарний індекс підтримки",
};
export function reasonLabel(reason: string): string { return reasons[reason] ?? reasons[reason.split(":").at(-1) ?? ""] ?? "Причина збереженої недоступності"; }
export const componentNames: Record<string, string> = { hrv: "HRV SDNN", rhr: "Пульс у спокої", duration: "Тривалість сну", regularity: "Регулярність сну", load: "Нещодавня активність", activity: "Відповідність рутині" };
