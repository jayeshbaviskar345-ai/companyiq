"use client";

import { useEffect, useState, type ReactElement } from "react";
import { ArrowDownToLine } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts";
import { Card } from "@/components/ui/card";

export type LiveChart = {
  chart_id: string;
  title: string;
  chart_type: "bar" | "line" | "pie" | "donut" | "histogram" | "scatter" | "heatmap";
  explanation: string;
  x_axis: { data_key: string; label: string; data_type: string };
  y_axis: Array<{ data_key: string; label: string; data_type: string }>;
  source_columns: string[];
  data: Array<Record<string, string | number | boolean | null>>;
};

const palette = ["#526de5", "#35a59a", "#8972e8", "#e58a52", "#d95f8d", "#7d8da8", "#4d9ac7", "#b28b3d"];
const axis = { axisLine: false, tickLine: false, tick: { fill: "#8792a7", fontSize: 9 } };
const grid = "#edf0f5";

function readyChart() { const [ready, setReady] = useState(false); useEffect(() => setReady(true), []); return ready; }
function ChartCanvas({ children, height = 240 }: { children: ReactElement; height?: number }) { const ready = readyChart(); return <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={ready ? { width: 560, height } : undefined}>{children}</ResponsiveContainer>; }
function exportChart(id: string) { const svg = document.getElementById(id)?.querySelector("svg.recharts-surface"); if (!svg) return; const clone = svg.cloneNode(true) as SVGSVGElement; clone.setAttribute("xmlns", "http://www.w3.org/2000/svg"); clone.setAttribute("width", String(svg.clientWidth || 640)); clone.setAttribute("height", String(svg.clientHeight || 280)); const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(clone)], { type: "image/svg+xml" })); const link = document.createElement("a"); link.href = url; link.download = `${id}.svg`; link.click(); URL.revokeObjectURL(url); }
function valueOf(value: unknown) { return typeof value === "number" ? value : Number(value ?? 0); }
function tooltip() { return { border: "1px solid #e2e8f0", borderRadius: 9, fontSize: 10 }; }

export function LiveChartGrid({ charts }: { charts: LiveChart[] }) {
  if (!charts.length) return <Card className="border-slate-200/80 px-5 py-12 text-center"><p className="text-xs text-slate-500">The selected dataset did not contain enough valid structure for chart recommendations.</p></Card>;
  return <section aria-label="Live recommended charts" className="grid grid-cols-1 gap-4 xl:grid-cols-2">{charts.map((chart) => <LiveChartCard key={chart.chart_id} chart={chart} />)}</section>;
}

function LiveChartCard({ chart }: { chart: LiveChart }) {
  const xKey = chart.x_axis.data_key;
  const yKey = chart.y_axis[0]?.data_key ?? "value";
  const id = `live-chart-${chart.chart_id}`;
  const common = <><CartesianGrid stroke={grid} vertical={false} /><Tooltip contentStyle={tooltip()} /></>;
  let visualization: ReactElement;
  if (chart.chart_type === "line") visualization = <LineChart data={chart.data} margin={{ top: 8, right: 12, left: -18, bottom: 2 }}>{common}<XAxis dataKey={xKey} {...axis} /><YAxis {...axis} /><Line type="monotone" dataKey={yKey} name={chart.y_axis[0]?.label} stroke={palette[0]} strokeWidth={2.5} dot={false} activeDot={{ r: 4 }} /></LineChart>;
  else if (chart.chart_type === "scatter") visualization = <ScatterChart margin={{ top: 8, right: 12, left: -12, bottom: 2 }}>{common}<XAxis type="number" dataKey={xKey} name={chart.x_axis.label} {...axis} /><YAxis type="number" dataKey={yKey} name={chart.y_axis[0]?.label} {...axis} /><Scatter data={chart.data} fill={palette[1]} /></ScatterChart>;
  else if (chart.chart_type === "pie" || chart.chart_type === "donut") visualization = <PieChart><Tooltip contentStyle={tooltip()} /><Pie data={chart.data} dataKey={yKey} nameKey={xKey} innerRadius={chart.chart_type === "donut" ? 52 : 0} outerRadius={82} paddingAngle={chart.chart_type === "donut" ? 2 : 0} stroke="none">{chart.data.map((entry, index) => <Cell key={`${String(entry[xKey])}-${index}`} fill={palette[index % palette.length]} />)}</Pie></PieChart>;
  else if (chart.chart_type === "heatmap") visualization = <BarChart data={chart.data.slice(0, 60)} layout="vertical" margin={{ top: 4, right: 10, left: 12, bottom: 2 }}>{common}<XAxis type="number" domain={[-1, 1]} {...axis} /><YAxis type="category" dataKey="row" width={88} {...axis} /><Bar dataKey="value" name="Correlation" radius={[0, 3, 3, 0]}>{chart.data.slice(0, 60).map((entry, index) => <Cell key={`${String(entry.row)}-${String(entry.column)}-${index}`} fill={valueOf(entry.value) >= 0 ? palette[0] : "#d98c8c"} fillOpacity={Math.max(0.25, Math.abs(valueOf(entry.value)))} />)}</Bar></BarChart>;
  else visualization = <BarChart data={chart.data} margin={{ top: 8, right: 12, left: -18, bottom: 2 }}>{common}<XAxis dataKey={chart.chart_type === "histogram" ? "range" : xKey} {...axis} angle={chart.data.length > 8 ? -25 : 0} textAnchor={chart.data.length > 8 ? "end" : "middle"} height={chart.data.length > 8 ? 48 : 24} /><YAxis {...axis} /><Bar dataKey={chart.chart_type === "histogram" ? "count" : yKey} name={chart.chart_type === "histogram" ? "Observations" : chart.y_axis[0]?.label} fill={palette[0]} radius={[3, 3, 0, 0]} maxBarSize={28} /></BarChart>;
  return <Card className="border-slate-200/80 shadow-[0_2px_10px_rgba(24,39,75,0.035)]"><div className="border-b border-slate-100 px-4 py-4 sm:px-5"><div className="flex items-start justify-between gap-3"><div><h3 className="text-[12px] font-semibold text-[#17233d]">{chart.title}</h3><p className="mt-1 text-[10px] leading-4 text-slate-400">{chart.explanation}</p></div><button type="button" onClick={() => exportChart(id)} aria-label={`Export ${chart.title}`} className="grid size-8 shrink-0 place-items-center rounded-lg border border-slate-200 bg-white text-slate-500 hover:text-[#526de5]"><ArrowDownToLine className="size-3.5" /></button></div><p className="mt-2 text-[9px] text-slate-400">Source: {chart.source_columns.join(", ")}</p></div><div id={id} className={`h-[250px] p-3 ${chart.chart_type === "pie" || chart.chart_type === "donut" ? "mx-auto max-w-[420px]" : "w-full"}`} role="img" aria-label={`${chart.title} based on live dataset values`}><ChartCanvas>{visualization}</ChartCanvas></div></Card>;
}
