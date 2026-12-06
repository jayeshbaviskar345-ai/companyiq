"use client";

import { useEffect, useState, type ReactElement, type ReactNode } from "react";
import { ArrowDownToLine } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, CardContent } from "@/components/ui/card";
import type { MonthlyAnalyticsPoint, RegionAnalyticsMetric, ExpenseCategoryMetric, CustomerSegmentMetric } from "@/lib/analytics-data";

const blue = "#526de5";
const violet = "#8972e8";
const teal = "#35a59a";
const grid = "#edf0f5";
const axis = "#8792a7";

function useChartReady() {
  const [ready, setReady] = useState(false);
  useEffect(() => setReady(true), []);
  return ready;
}

function SizedChart({ children, width = 560, height = 230 }: { children: ReactElement; width?: number; height?: number }) {
  const ready = useChartReady();
  return <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={ready ? { width, height } : undefined}>{children}</ResponsiveContainer>;
}

function exportChart(id: string) {
  const svg = document.getElementById(id)?.querySelector("svg.recharts-surface");
  if (!svg) return;
  const clone = svg.cloneNode(true) as SVGSVGElement;
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  clone.setAttribute("width", String(svg.clientWidth || 640));
  clone.setAttribute("height", String(svg.clientHeight || 280));
  const blob = new Blob([new XMLSerializer().serializeToString(clone)], { type: "image/svg+xml;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${id}.svg`;
  link.click();
  URL.revokeObjectURL(url);
}

function ChartFrame({ id, title, subtitle, children }: { id: string; title: string; subtitle: string; children: ReactNode }) {
  return <Card className="h-full border-slate-200/80 shadow-[0_2px_10px_rgba(24,39,75,0.035)]">
    <CardContent className="p-4 sm:p-5">
      <div className="mb-3 flex items-start justify-between gap-3"><div className="min-w-0"><h3 className="text-[12px] font-semibold text-[#17233d]">{title}</h3><p className="mt-1 text-[10px] text-slate-400">{subtitle}</p></div><button type="button" onClick={() => exportChart(id)} aria-label={`Export ${title} chart as SVG image`} title="Export chart as SVG" className="grid size-8 shrink-0 place-items-center rounded-lg border border-slate-200 bg-white text-slate-500 transition hover:border-slate-300 hover:bg-slate-50 hover:text-[#526de5]"><ArrowDownToLine aria-hidden="true" className="size-3.5" /></button></div>
      <div id={id} className="h-[230px] w-full" role="img" aria-label={`${title} demonstration chart`}>{children}</div>
    </CardContent>
  </Card>;
}

const axisProps = { axisLine: false, tickLine: false, tick: { fill: axis, fontSize: 9 } };
const currencyTip = (value: unknown) => [`$${Number(value).toLocaleString("en-US")}K`, ""];

export function RevenueTrendChart({ data, compare }: { data: MonthlyAnalyticsPoint[]; compare: boolean }) {
  return <ChartFrame id="analytics-revenue-trend" title="Revenue over time" subtitle="Monthly revenue · USD thousands">
    <SizedChart><LineChart data={data} margin={{ top: 8, right: 8, left: -18, bottom: 2 }}><CartesianGrid stroke={grid} vertical={false} /><XAxis dataKey="month" {...axisProps} /><YAxis {...axisProps} tickFormatter={(v: number) => `$${v}`} /><Tooltip formatter={(value) => currencyTip(value)} contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 9, fontSize: 10 }} /><Legend wrapperStyle={{ fontSize: 10, paddingTop: 5 }} /><Line type="monotone" dataKey="revenue" name="Revenue" stroke={blue} strokeWidth={2.5} dot={false} activeDot={{ r: 4 }} />{compare && <Line type="monotone" dataKey="priorRevenue" name="Previous period" stroke="#aab4c9" strokeWidth={2} strokeDasharray="5 4" dot={false} />}</LineChart></SizedChart>
  </ChartFrame>;
}

export function MonthlyRevenueChart({ data }: { data: MonthlyAnalyticsPoint[] }) {
  return <ChartFrame id="analytics-monthly-comparison" title="Monthly revenue comparison" subtitle="Current and previous period · USD thousands">
    <SizedChart><BarChart data={data} barGap={3} margin={{ top: 8, right: 7, left: -18, bottom: 2 }}><CartesianGrid stroke={grid} vertical={false} /><XAxis dataKey="month" {...axisProps} /><YAxis {...axisProps} tickFormatter={(v: number) => `$${v}`} /><Tooltip formatter={(value) => currencyTip(value)} contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 9, fontSize: 10 }} /><Legend wrapperStyle={{ fontSize: 10, paddingTop: 5 }} /><Bar dataKey="revenue" name="Revenue" fill={blue} radius={[3, 3, 0, 0]} maxBarSize={18} /><Bar dataKey="priorRevenue" name="Previous period" fill="#cbd3e2" radius={[3, 3, 0, 0]} maxBarSize={18} /></BarChart></SizedChart>
  </ChartFrame>;
}

export function RevenueGrowthChart({ data }: { data: MonthlyAnalyticsPoint[] }) {
  return <ChartFrame id="analytics-revenue-growth" title="Revenue growth" subtitle="Monthly year-over-year change · percent">
    <SizedChart><LineChart data={data} margin={{ top: 8, right: 10, left: -18, bottom: 2 }}><CartesianGrid stroke={grid} vertical={false} /><XAxis dataKey="month" {...axisProps} /><YAxis {...axisProps} tickFormatter={(v: number) => `${v}%`} /><Tooltip formatter={(value) => [`${Number(value).toFixed(1)}%`, "Growth"]} contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 9, fontSize: 10 }} /><Legend wrapperStyle={{ fontSize: 10, paddingTop: 5 }} /><Line type="monotone" dataKey="revenueGrowth" name="Revenue growth" stroke={teal} strokeWidth={2.5} dot={{ r: 2.5 }} /></LineChart></SizedChart>
  </ChartFrame>;
}

export function RevenueExpensesChart({ data }: { data: MonthlyAnalyticsPoint[] }) {
  return <ChartFrame id="analytics-revenue-expenses" title="Revenue vs expenses" subtitle="Monthly operating performance · USD thousands">
    <SizedChart><BarChart data={data} barGap={3} margin={{ top: 8, right: 7, left: -18, bottom: 2 }}><CartesianGrid stroke={grid} vertical={false} /><XAxis dataKey="month" {...axisProps} /><YAxis {...axisProps} tickFormatter={(v: number) => `$${v}`} /><Tooltip formatter={(value) => currencyTip(value)} contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 9, fontSize: 10 }} /><Legend wrapperStyle={{ fontSize: 10, paddingTop: 5 }} /><Bar dataKey="revenue" name="Revenue" fill={blue} radius={[3, 3, 0, 0]} maxBarSize={18} /><Bar dataKey="expenses" name="Operating expenses" fill="#cbd3e2" radius={[3, 3, 0, 0]} maxBarSize={18} /></BarChart></SizedChart>
  </ChartFrame>;
}

export function NetProfitChart({ data }: { data: MonthlyAnalyticsPoint[] }) {
  return <ChartFrame id="analytics-net-profit" title="Net profit trend" subtitle="Monthly net profit · USD thousands">
    <SizedChart><LineChart data={data} margin={{ top: 8, right: 8, left: -18, bottom: 2 }}><CartesianGrid stroke={grid} vertical={false} /><XAxis dataKey="month" {...axisProps} /><YAxis {...axisProps} tickFormatter={(v: number) => `$${v}`} /><Tooltip formatter={(value) => currencyTip(value)} contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 9, fontSize: 10 }} /><Legend wrapperStyle={{ fontSize: 10, paddingTop: 5 }} /><Line type="monotone" dataKey="profit" name="Net profit" stroke={teal} strokeWidth={2.5} dot={false} activeDot={{ r: 4 }} /></LineChart></SizedChart>
  </ChartFrame>;
}

export function GrossMarginChart({ data }: { data: MonthlyAnalyticsPoint[] }) {
  return <ChartFrame id="analytics-gross-margin" title="Gross profit margin" subtitle="Monthly margin rate · percent">
    <SizedChart><LineChart data={data} margin={{ top: 8, right: 10, left: -18, bottom: 2 }}><CartesianGrid stroke={grid} vertical={false} /><XAxis dataKey="month" {...axisProps} /><YAxis domain={[35, 45]} {...axisProps} tickFormatter={(v: number) => `${v}%`} /><Tooltip formatter={(value) => [`${Number(value).toFixed(1)}%`, "Gross margin"]} contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 9, fontSize: 10 }} /><Legend wrapperStyle={{ fontSize: 10, paddingTop: 5 }} /><Line type="monotone" dataKey="grossMargin" name="Gross margin" stroke={violet} strokeWidth={2.5} dot={{ r: 2.5 }} /></LineChart></SizedChart>
  </ChartFrame>;
}

function DonutLegend({ items }: { items: Array<{ name: string; value: number; color: string; detail?: string }> }) {
  return <div className="mt-2 grid grid-cols-2 gap-x-4 gap-y-2 border-t border-slate-100 pt-3">{items.map((item) => <div key={item.name} className="flex min-w-0 items-center gap-1.5 text-[9px]"><span className="size-2 shrink-0 rounded-sm" style={{ backgroundColor: item.color }} /><span className="min-w-0 flex-1 truncate text-slate-500">{item.name}</span><span className="shrink-0 font-semibold text-slate-700">{item.detail ?? item.value}</span></div>)}</div>;
}

function DonutPanel({ id, title, subtitle, items, centerLabel, centerValue }: { id: string; title: string; subtitle: string; items: Array<{ name: string; value: number; color: string; detail?: string }>; centerLabel: string; centerValue: string }) {
  return <Card className="h-full border-slate-200/80 shadow-[0_2px_10px_rgba(24,39,75,0.035)]"><CardContent className="p-4 sm:p-5"><div className="mb-3 flex items-start justify-between gap-3"><div><h3 className="text-[12px] font-semibold text-[#17233d]">{title}</h3><p className="mt-1 text-[10px] text-slate-400">{subtitle}</p></div><button type="button" onClick={() => exportChart(id)} aria-label={`Export ${title} chart as SVG image`} title="Export chart as SVG" className="grid size-8 shrink-0 place-items-center rounded-lg border border-slate-200 bg-white text-slate-500 hover:text-[#526de5]"><ArrowDownToLine aria-hidden="true" className="size-3.5" /></button></div><div id={id} className="relative mx-auto h-[190px] w-[190px]" role="img" aria-label={`${title} demonstration chart`}><SizedChart width={190} height={190}><PieChart><Pie data={items} dataKey="value" nameKey="name" innerRadius={58} outerRadius={82} paddingAngle={2} stroke="none">{items.map((item) => <Cell key={item.name} fill={item.color} />)}</Pie><Tooltip formatter={(value, name) => [Number(value).toLocaleString("en-US"), name]} contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 9, fontSize: 10 }} /></PieChart></SizedChart><div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center"><span className="text-lg font-semibold tracking-tight text-[#17233d]">{centerValue}</span><span className="text-[9px] text-slate-400">{centerLabel}</span></div></div><DonutLegend items={items} /></CardContent></Card>;
}

export function ExpenseBreakdownChart({ items }: { items: ExpenseCategoryMetric[] }) {
  const total = items.reduce((sum, item) => sum + item.value, 0);
  return <DonutPanel id="analytics-expense-breakdown" title="Expense breakdown" subtitle="Operating spend by category · USD thousands" items={items.map((i) => ({ name: i.name, value: i.value, color: i.color, detail: `${((i.value / total) * 100).toFixed(0)}%` }))} centerLabel="total spend" centerValue={`$${(total / 1000).toFixed(2)}M`} />;
}

export function RegionalPerformanceChart({ items }: { items: RegionAnalyticsMetric[] }) {
  return <ChartFrame id="analytics-region-comparison" title="Revenue and profit by region" subtitle="Trailing-period contribution · USD thousands"><SizedChart><BarChart data={items} barGap={4} layout="vertical" margin={{ top: 4, right: 8, left: 6, bottom: 2 }}><CartesianGrid stroke={grid} horizontal={false} /><XAxis type="number" {...axisProps} tickFormatter={(v: number) => `$${v}`} /><YAxis type="category" dataKey="name" width={78} {...axisProps} /><Tooltip formatter={(value) => currencyTip(value)} contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 9, fontSize: 10 }} /><Legend wrapperStyle={{ fontSize: 10, paddingTop: 5 }} /><Bar dataKey="revenue" name="Revenue" fill={blue} radius={[0, 4, 4, 0]} maxBarSize={15} /><Bar dataKey="profit" name="Net profit" fill={teal} radius={[0, 4, 4, 0]} maxBarSize={15} /></BarChart></SizedChart></ChartFrame>;
}

export function RegionalContributionChart({ items }: { items: RegionAnalyticsMetric[] }) {
  const total = items.reduce((sum, item) => sum + item.revenue, 0);
  return <DonutPanel id="analytics-regional-contribution" title="Regional contribution" subtitle="Share of total revenue" items={items.map((i) => ({ name: i.name, value: i.revenue, color: i.color, detail: `${i.share}%` }))} centerLabel="total revenue" centerValue={`$${(total / 1000).toFixed(2)}M`} />;
}

export function CustomerSegmentChart({ items }: { items: CustomerSegmentMetric[] }) {
  const total = items.reduce((sum, item) => sum + item.customers, 0);
  return <DonutPanel id="analytics-customer-segments" title="Customer segments" subtitle="Demonstration customer mix" items={items.map((i) => ({ name: i.name, value: i.customers, color: i.color, detail: `${i.share}%` }))} centerLabel="customers" centerValue={total.toLocaleString("en-US")} />;
}
