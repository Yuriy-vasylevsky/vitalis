"use client";
import { useEffect, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { localDate, number } from "../features/today/presentation";

export interface ChartRow { date: string; [key: string]: string | number | null }
export interface ChartSeries { key: string; label: string; color: string; dashed?: boolean }
export function TrendChart({ title, unit, rows, series, scale }: { title: string; unit: string; rows: ChartRow[]; series: ChartSeries[]; scale?: [number, number] }) {
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const hasValues = rows.some(row => series.some(item => typeof row[item.key] === "number"));
  return <div className="trend" role="group" aria-label={`${title}, ${unit}`}>
    <div className="trend-heading"><span>{title}</span><span>{unit}</span></div>
    {!hasValues ? <div className="chart-empty">Недостатньо збережених значень для графіка.<br /><small>Пропуски залишаються пропусками.</small></div> : mounted && <div className="chart-canvas" data-testid="history-chart">
      <ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <LineChart data={rows} margin={{ top: 12, right: 8, left: 0, bottom: 0 }} accessibilityLayer>
          <CartesianGrid vertical={false} stroke="#30372f" strokeDasharray="2 5" />
          <XAxis dataKey="date" tickFormatter={value => localDate(String(value), true)} tick={{ fill: "#9ba496", fontSize: 10 }} axisLine={false} tickLine={false} minTickGap={32} />
          <YAxis domain={scale ?? ["auto", "auto"]} tick={{ fill: "#9ba496", fontSize: 10 }} axisLine={false} tickLine={false} width={48} />
          <Tooltip labelFormatter={label => localDate(String(label))} formatter={(value, name) => [`${number(typeof value === "number" ? value : null)} ${unit}`, String(name)]} contentStyle={{ background: "#20271f", border: "1px solid #46523f", borderRadius: 12, color: "#f3f5ed", fontSize: 12 }} />
          {series.map(item => <Line key={item.key} type="linear" dataKey={item.key} name={item.label} stroke={item.color} strokeWidth={2} strokeDasharray={item.dashed ? "4 4" : undefined} connectNulls={false} dot={{ r: 2, fill: item.color, strokeWidth: 0 }} activeDot={{ r: 5 }} isAnimationActive={false} />)}
        </LineChart>
      </ResponsiveContainer>
    </div>}
    {hasValues && <div className="chart-legend">{series.map(item => <span key={item.key}><i style={{ background: item.color }} />{item.label}</span>)}</div>}
    <details className="chart-table"><summary>Значення графіка</summary><div className="table-scroll"><table><caption>{title}, {unit}</caption><thead><tr><th>Дата</th>{series.map(item => <th key={item.key}>{item.label}</th>)}</tr></thead><tbody>{rows.map(row => <tr key={row.date}><th>{row.date}</th>{series.map(item => { const value = row[item.key]; return <td key={item.key}>{number(typeof value === "number" ? value : null)}</td>; })}</tr>)}</tbody></table></div></details>
  </div>;
}
