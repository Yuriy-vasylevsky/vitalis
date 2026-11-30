"use client";
import { ChevronDown } from "lucide-react";
import { EnergySphere } from "../../components/energy-sphere";
import { Reasons, ScoreMetadata } from "./score-cards";
import { componentNames, number, reasonLabel } from "./presentation";
import type { ScoreDTO } from "../../types/api.generated";

export function SignatureVital({ score }: { score: ScoreDTO | null }) {
  const value = score?.status === "available" ? score.value : null;
  return <section className="signature-vital" data-testid="vital-card" aria-labelledby="vital-heading">
    <EnergySphere value={value} />
    <h1 id="vital-heading">VITAL Score</h1>
    <div className="signature-number"><strong data-testid="vital-value">{number(value, 0)}</strong><span>{value == null ? "немає оцінки" : "/ 100"}</span></div>
    <p className={`availability ${value == null ? "unavailable" : ""}`}><i />{value == null ? "Недоступно за обрану дату" : "Збережена оцінка за обрану дату"}</p>
    {value == null && <div className="missing-score"><p>{score?.reasons[0] ? reasonLabel(score.reasons[0]) : "Збереженого розрахунку немає."}</p>{score && <details><summary>Причини недоступності</summary><Reasons codes={score.reasons} /></details>}</div>}
  </section>;
}

export function SignatureRecovery({ score }: { score: ScoreDTO | null }) {
  const core = score?.variant === "core_only";
  return <section className="signature-recovery" data-testid="recovery-card" aria-labelledby="recovery-heading">
    <div className="recovery-summary"><div><p className="eyebrow">ОСОБИСТИЙ КОНТЕКСТ</p><h2 id="recovery-heading">Recovery</h2><p>{score ? core ? "Скорочений набір · 4 компоненти" : "Повний набір компонентів" : "Немає збереженого розрахунку"}</p></div><div className="recovery-number"><strong data-testid="recovery-value">{score?.status === "available" ? number(score.value, 0) : "—"}</strong><span>{score?.status === "available" ? "/ 100" : "недоступно"}</span></div></div>
    {core && <p className="core-note">Скорочений набір: нещодавня активність недоступна.</p>}
    <details className="recovery-details"><summary>Деталі Recovery <ChevronDown size={15} /></summary>
      {score?.explanation && <p className="saved-explanation">{score.explanation}</p>}
      {score?.status === "unavailable" && <Reasons codes={score.reasons} />}
      <div className="component-list">{score?.components.map(part => <details key={part.name} className="component-row"><summary><span>{componentNames[part.name] ?? part.name}</span><span>{part.contribution == null ? "—" : `${number(part.contribution)} б.`}</span></summary><div className="component-explanation"><p>Вага: {number(part.effective_weight, 3)} · підтримка: {number(part.support, 2)}.</p><p>Значення: {number(part.raw_value)} {part.unit ?? ""} · особистий орієнтир: {number(part.reference)}.</p>{part.reason && <Reasons codes={[part.reason]} />}</div></details>)}</div>
      <p className="quiet">Підтримка даними: {number(score?.support, 2)}. Це не ймовірність правильності.</p><ScoreMetadata score={score} />
    </details>
  </section>;
}
