"use client";
import { ArrowUpRight, CircleHelp, Moon, Activity, HeartPulse } from "lucide-react";
import type { ComponentDTO, DomainDayDTO, ScoreDTO } from "../../types/api.generated";
import { component, componentNames, duration, localDate, number, observation, reasonLabel } from "./presentation";

export function Reasons({ codes }: { codes: string[] }) {
  return <ul className="reasons">{codes.map(code => <li key={code}><span>{reasonLabel(code)}</span><code>{code}</code></li>)}</ul>;
}
export function ScoreMetadata({ score }: { score: ScoreDTO | null }) {
  if (!score) return <p className="quiet">Збереженого розрахунку немає.</p>;
  return <details className="score-metadata"><summary>Версії та розрахунок <CircleHelp size={13} /></summary><dl>
    <dt>Дата розрахунку</dt><dd>{score.target_date}</dd><dt>Точне значення API</dt><dd>{score.value == null ? "Недоступно" : String(score.value)}</dd><dt>Алгоритм</dt><dd>{score.algorithm_version}</dd>
    <dt>Baseline version</dt><dd className="hash">{score.baseline_version}</dd><dt>Calculation ID</dt><dd className="hash">{score.calculation_id}</dd>
    <dt>Обчислено UTC</dt><dd>{score.calculated_at}</dd><dt>Вхідний as_of</dt><dd>{score.input_as_of}</dd>
    {score.supersedes && <><dt>Попередня ревізія</dt><dd className="hash">{score.supersedes}</dd></>}
  </dl></details>;
}
export function VitalCard({ score, day }: { score: ScoreDTO | null; day: string }) {
  const value = score?.status === "available" ? score.value : null;
  const circumference = 2 * Math.PI * 82;
  return <section className="card vital-card" aria-labelledby="vital-heading" data-testid="vital-card">
    <div className="card-heading"><div><span className="eyebrow">ОСОБИСТИЙ ОРІЄНТИР</span><h2 id="vital-heading">VITAL Score</h2></div><span className={`status ${value == null ? "muted" : ""}`}>{value == null ? "Недоступно" : "Доступно"}</span></div>
    <div className="vital-content"><div className="score-orbit" role="img" aria-label={value == null ? "VITAL Score недоступний" : `VITAL Score ${number(value)} зі 100`}>
      <svg viewBox="0 0 200 200" aria-hidden="true"><circle className="orbit-track" cx="100" cy="100" r="82" /><circle className="orbit-progress" cx="100" cy="100" r="82" strokeDasharray={circumference} strokeDashoffset={value == null ? circumference : circumference * (1 - value / 100)} /></svg>
      <div className="orbit-number"><strong data-testid="vital-value">{number(value, 0)}</strong><span>{value == null ? "немає оцінки" : "зі 100"}</span></div>
    </div><div className="vital-caption"><p className="editorial">Дані вашого дня.<br />У власному контексті.</p><p>Особистий відносний показник зі збережених вимірювань.</p><div className="date-note">{localDate(day)}<br /><span>{score ? score.algorithm_version.replace("vitalis-relative-wellness-", "v") : "Немає збереженого розрахунку"}</span></div></div></div>
    {score && value == null && <Reasons codes={score.reasons} />}
    <div className="vital-footer"><span>100 — відсутність обраних відносних штрафів, а не ідеальне здоров’я.</span><ArrowUpRight size={18} aria-hidden="true" /></div>
    {score && <span className="baseline-tag" title={score.baseline_version}>База · {score.baseline_version.slice(0, 12)}… · показ округлено</span>}<ScoreMetadata score={score} />
  </section>;
}

export function RecoveryCard({ score }: { score: ScoreDTO | null }) {
  const core = score?.variant === "core_only";
  return <section className="card recovery-card" aria-labelledby="recovery-heading" data-testid="recovery-card">
    <div className="card-heading"><div><span className="eyebrow">ВІДНОВЛЕННЯ</span><h2 id="recovery-heading">Recovery</h2></div><span className="variant">{score ? core ? "4 компоненти" : "Повний набір" : "Немає даних"}</span></div>
    <div className="recovery-value"><strong data-testid="recovery-value">{number(score?.value, 0)}</strong><span>{score?.status === "available" ? "/ 100 · доступно" : "оцінка недоступна"}</span></div>
    {core && <p className="core-note">Скорочений набір: нещодавня активність недоступна. Чотири основні компоненти оцінюються за збереженими вагами.</p>}
    <div className="component-list">{score?.components.map(part => <details key={part.name} className="component-row"><summary><span className="component-name">{componentNames[part.name] ?? part.name}</span><span className="mini-track"><i style={{ width: part.value == null ? "0%" : `${part.value}%` }} /></span><span className="contribution">{part.contribution == null ? "—" : `${number(part.contribution)} б.`}</span></summary>
      <div className="component-explanation"><p>Внесок і вага надійшли з API. Вага: {number(part.effective_weight, 3)}. Індекс підтримки: {number(part.support, 2)}.</p>{part.reason && <Reasons codes={[part.reason]} />}<p>Значення: {number(part.raw_value)} {part.unit ?? ""} · особистий орієнтир: {number(part.reference)} {part.unit ?? ""}</p></div>
    </details>)}</div>
    {score?.status === "unavailable" && <Reasons codes={score.reasons} />}
    <div className="card-foot">Індекс підтримки <strong>{number(score?.support, 2)}</strong><small>Операційний індекс, не ймовірність правильності.</small></div>
    <ScoreMetadata score={score} />
  </section>;
}

function Reference({ part, formatter }: { part?: ComponentDTO; formatter?: (v: number | null) => string }) {
  return <span className="reference">Особистий орієнтир: {formatter ? formatter(part?.reference ?? null) : number(part?.reference)} {formatter ? "" : part?.unit ?? ""}</span>;
}
export function SleepCard({ data, vital }: { data: DomainDayDTO; vital: ScoreDTO | null }) {
  const session = data.sleep.length === 1 ? data.sleep[0] : null;
  const regularity = component(vital, "regularity"); const part = component(vital, "duration");
  const stages = [{ label: "REM", value: session?.stages.rem_minutes, color: "#b6c9e8" }, { label: "Основний", value: session?.stages.core_minutes, color: "#879bba" }, { label: "Глибокий", value: session?.stages.deep_minutes, color: "#566b8a" }];
  return <section className="card metric-card" aria-labelledby="sleep-heading"><div className="card-heading"><h2 id="sleep-heading"><Moon size={19} />Сон</h2><span className="micro-label">{session?.total_minutes != null ? "Тривалість відома" : "Тривалість невідома"}</span></div>
    <div className="metric-large">{duration(session?.total_minutes)}</div><Reference part={part} formatter={duration} />
    <div className="sleep-stage-track" aria-hidden="true">{stages.filter(stage => stage.value != null).map(stage => <i key={stage.label} style={{ flexGrow: stage.value!, background: stage.color }} />)}</div>
    <div className="stage-grid">{stages.map(stage => <div key={stage.label}><span><i style={{ background: stage.color }} />{stage.label}</span><strong>{stage.value == null ? "Невідомо" : `${number(stage.value, 0)} хв`}</strong></div>)}</div>
    {stages.some(stage => stage.value == null) && <p className="quiet">Частина стадій невідома; пропуски не заповнюються.</p>}
    <div className="metric-bottom"><span>Регулярність сну</span><strong>{number(regularity?.value, 0)}{regularity?.value != null ? " / 100" : ""}</strong></div>
    {regularity?.reason && <details className="reason-detail"><summary>Чому регулярність недоступна?</summary><Reasons codes={[regularity.reason]} /></details>}
  </section>;
}

export function HeartCard({ data, vital }: { data: DomainDayDTO; vital: ScoreDTO | null }) {
  const hrv = observation(data, "hrv_sdnn"), rhr = observation(data, "resting_heart_rate");
  return <section className="card metric-card" aria-labelledby="heart-heading"><div className="card-heading"><h2 id="heart-heading"><HeartPulse size={19} />Серце</h2><span className="micro-label">Збережені вимірювання</span></div>
    <div className="heart-stat"><div><span>HRV · SDNN</span><strong>{number(hrv)} <small>мс</small></strong><Reference part={component(vital, "hrv")} /></div><div><span>Пульс у спокої</span><strong>{number(rhr)} <small>уд/хв</small></strong><Reference part={component(vital, "rhr")} /></div></div>
    {hrv == null && <p className="quiet">HRV SDNN за цю дату відсутній або неоднозначний.</p>}
    <details className="reason-detail"><summary>Джерело й час вимірювань</summary>{data.measurements.filter(m => ["hrv_sdnn", "resting_heart_rate"].includes(m.metric)).map(m => <p key={m.id}>{m.metric} · {m.value == null ? "Невідомо" : `${number(m.value)} ${m.unit}`}<br /><span className="quiet">{m.provenance.source} · {m.provenance.device ?? "Джерело без назви пристрою"} · {new Intl.DateTimeFormat("uk-UA", { timeZone: data.timezone, hour: "2-digit", minute: "2-digit" }).format(new Date(m.measured_at))}</span></p>)}</details>
    <p className="quiet footnote">SDNN у мілісекундах. Особиста база — контекст, а не медична норма.</p>
  </section>;
}

export function ActivityCard({ data, vital }: { data: DomainDayDTO; vital: ScoreDTO | null }) {
  const summary = data.summary, adherence = component(vital, "activity");
  return <section className="card metric-card" aria-labelledby="activity-heading"><div className="card-heading"><h2 id="activity-heading"><Activity size={19} />Активність</h2><span className="micro-label">Записані дані</span></div>
    <div className="metric-large">{number(summary?.steps, 0)} <small>кроків</small></div>
    <div className="activity-secondary"><div><span>Активна енергія</span><strong>{number(summary?.active_energy, 0)} <small>ккал</small></strong></div><div><span>Тренування · записано</span><strong>{number(summary?.workout_minutes, 0)} <small>хв</small></strong></div></div>
    <div className="metric-bottom"><span>Відповідність рутині</span><strong>{number(adherence?.value, 0)}{adherence?.value != null ? " / 100" : ""}</strong></div>
    <p className="quiet">Більше не означає краще: оцінка описує відповідність особистій рутині.</p><p className="source-note">Описовий підсумок fixture · {summary?.source ?? "немає запису"}. Відсутність тренувань не доводить відпочинок.</p>
  </section>;
}
