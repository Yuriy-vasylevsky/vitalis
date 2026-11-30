"use client";
import { useEffect, useId, useRef, useState, type CSSProperties } from "react";

/** Presentation bands only. They are not clinical thresholds or an Energy Score. */
export function sphereAppearance(value: number | null) {
  if (value == null || !Number.isFinite(value)) return "neutral";
  return value < 40 ? "low" : value < 70 ? "moderate" : "bright";
}

const points = Array.from({ length: 84 }, (_, index) => {
  const halo = index >= 48;
  const angle = index * 2.399963229728653;
  const radius = halo ? 146 + (index % 7) * 3.8 : 112 * Math.sqrt((index + .5) / 48);
  return { x: 200 + Math.cos(angle) * radius, y: 200 + Math.sin(angle) * radius * (halo ? .94 : .83), size: .7 + (index % 5) * .32, halo };
});

export function EnergySphere({ value }: { value: number | null }) {
  const ref = useRef<HTMLDivElement>(null);
  const identity = useId().replace(/:/g, "");
  const [visible, setVisible] = useState(true);
  const [foreground, setForeground] = useState(true);
  useEffect(() => {
    const update = () => setForeground(!document.hidden);
    update(); document.addEventListener("visibilitychange", update);
    const observer = typeof IntersectionObserver === "undefined" ? null : new IntersectionObserver(entries => setVisible(entries[0]?.isIntersecting ?? false));
    if (ref.current) observer?.observe(ref.current);
    return () => { observer?.disconnect(); document.removeEventListener("visibilitychange", update); };
  }, []);
  const appearance = sphereAppearance(value);
  let palette: CSSProperties | undefined;
  if (appearance !== "neutral" && value != null) {
    // Interpolate paint only; never create or return a health metric.
    const level = Math.max(0, Math.min(100, value));
    const start = level < 50 ? [215, 121, 113] : [185, 202, 134];
    const end = level < 50 ? [185, 202, 134] : [115, 218, 151];
    const blend = level < 50 ? level / 50 : (level - 50) / 50;
    const rgb = start.map((channel, index) => Math.round(channel + (end[index] - channel) * blend)).join(",");
    palette = { "--light": `rgb(${rgb})`, "--light-rgb": rgb } as CSSProperties;
  }
  return <div ref={ref} style={palette} className="energy-sphere" data-testid="energy-sphere" data-appearance={appearance} data-paused={!visible || !foreground} role="img" aria-label={appearance === "neutral" ? "Нейтральна скляна сфера: VITAL Score недоступний" : "Скляна сфера: колір відображає лише наявний VITAL Score"}>
    <div className="sphere-ambient" aria-hidden="true" />
    <div className="sphere-breath" aria-hidden="true">
      <div className="sphere-glass"><div className="glass-reflection reflection-left" /><div className="glass-reflection reflection-right" /><div className="glass-reflection reflection-top" /><div className="glass-bottom" /></div>
      <svg viewBox="0 0 400 400" className="sphere-particles" aria-hidden="true">
        <defs><clipPath id={`inner-${identity}`}><circle cx="200" cy="200" r="127" /></clipPath><linearGradient id={`flow-${identity}`} x1="0" y1="0" x2="1" y2="1"><stop stopColor="currentColor" stopOpacity="0" /><stop offset=".45" stopColor="currentColor" stopOpacity=".8" /><stop offset="1" stopColor="currentColor" stopOpacity=".12" /></linearGradient></defs>
        <g clipPath={`url(#inner-${identity})`}>
          <g className="sphere-streams" fill="none" stroke={`url(#flow-${identity})`}>
            {[0, 1, 2, 3, 4, 5].map(index => <path key={index} d="M96 77 C32 235 342 120 294 258 C256 337 89 269 114 191 C133 131 270 153 273 106" strokeWidth={index === 0 ? 2.6 : .65} transform={`translate(${index * 2} ${index * 1.4}) rotate(${index * 3 - 8} 200 200)`} />)}
          </g>
          {[0, 1, 2].map(group => <g key={group} className={`inner-particle-drift drift-${group}`}>{points.filter((point, index) => !point.halo && index % 3 === group).map((point, index) => <g key={index}><circle cx={point.x} cy={point.y} r={point.size * 3} opacity=".08" /><circle cx={point.x} cy={point.y} r={point.size} opacity={.4 + (index % 4) * .15} /></g>)}</g>)}
        </g>
        {[0, 1].map(group => <g key={group} className={`halo-orbit halo-${group}`}>{points.filter((point, index) => point.halo && index % 2 === group).map((point, index) => <g key={index}><circle cx={point.x} cy={point.y} r={point.size * 3} opacity=".07" /><circle cx={point.x} cy={point.y} r={point.size * .8} opacity={.3 + (index % 4) * .15} /></g>)}</g>)}
      </svg>
      <div className="sphere-rim" />
    </div>
    <div className="sphere-ground" aria-hidden="true" />
  </div>;
}
