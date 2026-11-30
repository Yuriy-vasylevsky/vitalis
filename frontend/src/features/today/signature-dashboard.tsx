"use client";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { ChevronLeft, ChevronRight, Clock3, LayoutDashboard, RefreshCw, Settings2, UserRound, X } from "lucide-react";
import { DevelopmentLabel } from "../../components/development-label";
import { TrendChart, type ChartRow } from "../../components/trend-chart";
import { useToday } from "../../hooks/use-today";
import { localDate, number, selected } from "./presentation";
import { SignatureVital, SignatureRecovery } from "./signature-cards";
import { ScoreMetadata } from "./score-cards";
import type { ScoresDTO } from "../../types/api.generated";

function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    const overflow = document.body.style.overflow; document.body.style.overflow = "hidden";
    ref.current?.querySelector<HTMLButtonElement>("button")?.focus();
    return () => { document.body.style.overflow = overflow; previous?.focus(); };
  }, []);
  return createPortal(<div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}><div ref={ref} className="modal" role="dialog" aria-modal="true" aria-labelledby="dialog-title" onKeyDown={event => {
    if (event.key === "Escape") onClose();
    if (event.key === "Tab") {
      const controls = ref.current?.querySelectorAll<HTMLElement>('button,select,input,a[href],[tabindex="0"]');
      if (!controls?.length) return;
      const first = controls[0], last = controls[controls.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
  }}><div className="modal-heading"><h2 id="dialog-title">{title}</h2><button className="icon-button" aria-label="Закрити" onClick={onClose}><X size={20} /></button></div>{children}</div></div>, document.body);
}

function scoreSeries(page: ScoresDTO) {
  const versions = Array.from(new Set(page.days.flatMap(day => { const score = selected(day, "vital"); return score ? [score.algorithm_version] : []; }))).sort();
  const series = versions.map((version, index) => ({ key: `v${index}`, label: version.replace("vitalis-relative-wellness-", "v"), color: index ? "#c9d2cc" : "#8bc5a3", dashed: index > 0 }));
  const rows = page.days.map(day => {
    const score = selected(day, "vital"); const row: ChartRow = { date: day.date };
    versions.forEach((version, index) => { row[`v${index}`] = score?.algorithm_version === version && score.status === "available" ? score.value : null; });
    return row;
  });
  return { rows, series };
}

export function TodayDashboard() {
  const today = useToday(); const [modal, setModal] = useState<string | null>(null);
  const dashboard = today.data?.dashboard;
  const vital = dashboard ? selected(dashboard.scores, "vital") : null;
  const recovery = dashboard ? selected(dashboard.scores, "recovery") : null;
  function changeDate(delta: number) {
    if (!today.day) return;
    const calendar = new Date(`${today.day}T12:00:00Z`); calendar.setUTCDate(calendar.getUTCDate() + delta);
    today.chooseDay(calendar.toISOString().slice(0, 10));
  }
  return <>
    <div className="signature-app" inert={modal != null}>
      <a href="#main" className="skip-link">До вмісту</a>
      <header className="signature-header"><a className="signature-brand" href="#main">VITALIS<span /></a><div><button className="icon-button" aria-label="Оновити дані" onClick={today.refresh} disabled={today.state === "loading"}><RefreshCw size={17} className={today.state === "loading" ? "spin" : ""} /></button><button className="icon-button" aria-label="Налаштування" onClick={() => setModal("Профіль")}><Settings2 size={18} /></button></div></header>
      <main id="main" className="signature-main">
        <div className="signature-intro"><p className="eyebrow">ВАШ ЩОДЕННИЙ КОНТЕКСТ</p><p className="greeting">Ваш день. Ваш ритм.</p></div>
        <div className="signature-controls"><label className="profile-control"><UserRound size={14} /><span className="sr-only">Синтетичний профіль</span><select aria-label="Синтетичний профіль" value={today.profileId} disabled={!today.profiles.length} onChange={event => today.chooseProfile(event.target.value)}>{!today.profiles.length && <option value="">Завантаження…</option>}{today.profiles.map(profile => <option key={profile.id} value={profile.id}>{profile.name} — {profile.scenario}</option>)}</select></label><div className="date-control"><button className="icon-button" aria-label="Попередній день" disabled={!today.profile || today.day <= today.profile.first_date} onClick={() => changeDate(-1)}><ChevronLeft size={16} /></button><input aria-label="Дата профілю" type="date" min={today.profile?.first_date} max={today.profile?.last_date} value={today.day} onChange={event => today.chooseDay(event.target.value)} disabled={!today.profile} /><button className="icon-button" aria-label="Наступний день" disabled={!today.profile || today.day >= today.profile.last_date} onClick={() => changeDate(1)}><ChevronRight size={16} /></button></div></div>
        <p className="signature-date">{today.day && localDate(today.day)}<span>{today.profile?.timezone}</span></p>
        <div className="sr-only" aria-live="polite">{today.state === "loading" ? "Завантаження даних" : today.state === "error" ? today.error : `Дані завантажено: ${today.profile?.name}, ${today.day}`}</div>
        {today.state === "loading" && <section className="loading-state" role="status" aria-label="Завантаження dashboard"><div className="sphere-skeleton" /><p>Читаємо збережені дані…</p></section>}
        {today.state === "error" && <section className="error-state" role="alert"><h2>Не вдалося завантажити дані</h2><p>{today.error}</p><button className="primary-button" onClick={today.refresh}>Спробувати ще раз</button></section>}
        {today.state === "ready" && dashboard && today.data && <>
          {dashboard.scores.state === "no_persisted_result" && <p className="empty-notice">За цю дату немає збереженого розрахунку. Попередні оцінки не переносяться.</p>}
          <SignatureVital score={vital} />
          <SignatureRecovery score={recovery} />
          <section className="signature-history" aria-label="Історичний тренд"><div className="history-heading"><div><p className="eyebrow">У ВЛАСНОМУ РИТМІ</p><h2>Динаміка</h2></div><div className="range-control">{[7, 28].map(days => <button key={days} aria-pressed={today.range === days} onClick={() => today.setRange(days)}>{days} днів</button>)}</div></div><TrendChart title="VITAL Score" unit="/ 100" {...scoreSeries(today.data.scores)} scale={[0, 100]} /></section>
          <section className="signature-quality"><p>Підтримка даними <strong>{number(vital?.support, 2)}</strong><span>операційний індекс, не ймовірність правильності.</span></p><details><summary>Про оцінку та дані</summary><p>VITAL Score не вимірює фізіологічну енергію. Колір сфери — лише візуальне відображення індексу. Червоний не є медичним попередженням.</p><p>100 — відсутність обраних відносних штрафів, а не ідеальне здоров’я. Пропуски не заповнюються. Показ округлено.</p>{vital?.explanation && <blockquote>{vital.explanation}</blockquote>}<ScoreMetadata score={vital} /></details></section>
        </>}
        <footer className="signature-footer"><DevelopmentLabel /></footer>
      </main>
      <nav className="bottom-nav" aria-label="Мобільна навігація">{[{ name: "Сьогодні", icon: LayoutDashboard }, { name: "Історія", icon: Clock3 }, { name: "Профіль", icon: UserRound }].map(item => <button key={item.name} aria-current={item.name === "Сьогодні" ? "page" : undefined} onClick={() => item.name === "Сьогодні" ? window.scrollTo({ top: 0, behavior: "smooth" }) : setModal(item.name)}><item.icon size={19} /><span>{item.name}</span></button>)}</nav>
    </div>
    {modal && <Modal title={modal} onClose={() => setModal(null)}>{modal === "Профіль" ? <div className="settings-content"><p>{today.profile?.name} — {today.profile?.scenario}</p><p>{today.profile?.timezone} · {today.profile?.units}</p><p>Остання збережена дата: {today.profile?.last_date}</p><p>Синтетичні дані. У браузері зберігається лише ID обраного профілю.</p></div> : <div className="coming-soon"><p className="eyebrow">НЕЗАБАРОМ</p><p>Історія буде доступна в наступному етапі. Зараз переглядайте збережені дати й тренд на екрані «Сьогодні».</p><button className="primary-button" onClick={() => setModal(null)}>До огляду</button></div>}</Modal>}
  </>;
}
