"use client";

import { useState } from "react";
import type { ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowUpRight, MoreHorizontal } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { regionRevenue, revenueTrend } from "@/lib/dashboard-data";

const chartColors = { blue: "#526de5", teal: "#35a59a", violet: "#8972e8", grid: "#edf0f5", axis: "#8a94a7" };

function PanelHeading({ title, subtitle, action }: { title: string; subtitle: string; action?: ReactNode }) {
  return <div className="mb-4 flex items-start justify-between gap-3">
    <div><h2 className="text-[13px] font-semibold tracking-[-0.01em] text-[#17233d]">{title}</h2><p className="mt-1 text-[10px] text-slate-400">{subtitle}</p></div>
    {action}
  </div>;
}

function ChartTooltip({ active, payload, label }: { active?: boolean; payload?: Array<{ value: number; name: string; color?: string }>; label?: string }) {
  if (!active || !payload?.length) return null;
  return <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 shadow-lg">
    <p className="mb-1 text-[10px] font-medium text-slate-500">{label}</p>
    {payload.map((item) => <p key={item.name} className="text-[11px] font-semibold text-slate-800"><span className="mr-1.5 inline-block size-1.5 rounded-full" style={{ backgroundColor: item.color }} />{item.name}: ${item.value}K</p>)}
  </div>;
}

export function RevenueTrendChart() {
  const [range, setRange] = useState<"6M" | "12M">("12M");
  const data = range === "6M" ? revenueTrend.slice(-6) : revenueTrend;
  return <Card className="h-full border-slate-200/80 shadow-[0_1px_2px_rgba(16,24,40,0.03)]">
    <CardContent className="p-5 sm:p-6">
      <PanelHeading title="Revenue over time" subtitle="Monthly revenue · USD thousands" action={<div className="flex rounded-lg bg-slate-100 p-0.5" aria-label="Chart time range">
        {(["6M", "12M"] as const).map((value) => <button key={value} type="button" aria-pressed={range === value} onClick={() => setRange(value)} className={`rounded-md px-2.5 py-1 text-[10px] font-medium transition ${range === value ? "bg-white text-slate-800 shadow-sm" : "text-slate-500 hover:text-slate-700"}`}>{value}</button>)}
      </div>} />
      <div className="h-[225px] w-full" role="img" aria-label={`Monthly revenue line chart for the last ${range === "6M" ? "six" : "twelve"} months`}>
        <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={{ width: 640, height: 225 }}>
          <LineChart data={data} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
            <CartesianGrid stroke={chartColors.grid} vertical={false} />
            <XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fill: chartColors.axis, fontSize: 10 }} dy={9} />
            <YAxis axisLine={false} tickLine={false} tick={{ fill: chartColors.axis, fontSize: 10 }} tickFormatter={(value: number) => `$${value}`} />
            <Tooltip content={<ChartTooltip />} cursor={{ stroke: "#dfe4ef", strokeDasharray: "4 4" }} />
            <Line type="monotone" dataKey="revenue" name="Revenue" stroke={chartColors.blue} strokeWidth={2.5} dot={false} activeDot={{ r: 4, fill: chartColors.blue, stroke: "#fff", strokeWidth: 2 }} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-3 flex items-center gap-2 border-t border-slate-100 pt-3 text-[10px] text-slate-400"><span className="size-1.5 rounded-full bg-[#526de5]" />Revenue <span className="ml-auto inline-flex items-center gap-1 font-medium text-emerald-700"><ArrowUpRight className="size-3" />12.8% vs prior period</span></div>
    </CardContent>
  </Card>;
}

export function ProfitExpensesChart() {
  const data = revenueTrend.slice(-6);
  return <Card className="h-full border-slate-200/80 shadow-[0_1px_2px_rgba(16,24,40,0.03)]">
    <CardContent className="p-5 sm:p-6">
      <PanelHeading title="Profit vs expenses" subtitle="Monthly performance · USD thousands" action={<button type="button" aria-label="More chart options" className="grid size-7 place-items-center rounded-md text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"><MoreHorizontal className="size-4" /></button>} />
      <div className="h-[225px] w-full" role="img" aria-label="Bar chart comparing monthly net profit and operating expenses">
        <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={{ width: 440, height: 225 }}>
          <BarChart data={data} barGap={4} margin={{ top: 8, right: 3, left: -18, bottom: 0 }}>
            <CartesianGrid stroke={chartColors.grid} vertical={false} />
            <XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fill: chartColors.axis, fontSize: 10 }} dy={9} />
            <YAxis axisLine={false} tickLine={false} tick={{ fill: chartColors.axis, fontSize: 10 }} tickFormatter={(value: number) => `$${value}`} />
            <Tooltip content={<ChartTooltip />} cursor={{ fill: "#f7f8fb" }} />
            <Bar dataKey="profit" name="Net profit" fill={chartColors.blue} radius={[4, 4, 0, 0]} maxBarSize={14} />
            <Bar dataKey="expenses" name="Expenses" fill="#cfd6e5" radius={[4, 4, 0, 0]} maxBarSize={14} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-slate-100 pt-3 text-[10px] text-slate-500"><span className="inline-flex items-center gap-1.5"><i className="size-2 rounded-sm bg-[#526de5]" />Net profit</span><span className="inline-flex items-center gap-1.5"><i className="size-2 rounded-sm bg-[#cfd6e5]" />Operating expenses</span></div>
    </CardContent>
  </Card>;
}

export function RegionRevenueChart() {
  return <Card className="h-full border-slate-200/80 shadow-[0_1px_2px_rgba(16,24,40,0.03)]">
    <CardContent className="p-5 sm:p-6">
      <PanelHeading title="Revenue by region" subtitle="Share of trailing 12-month sales" action={<button type="button" aria-label="More chart options" className="grid size-7 place-items-center rounded-md text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"><MoreHorizontal className="size-4" /></button>} />
      <div className="flex flex-col items-center gap-5 sm:flex-row sm:justify-between lg:flex-col xl:flex-row">
        <div className="relative h-[172px] w-[172px] shrink-0" role="img" aria-label="Donut chart showing revenue share by region">
          <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 172, height: 172 }}>
            <PieChart>
              <Pie data={regionRevenue} dataKey="revenue" nameKey="name" innerRadius={57} outerRadius={77} paddingAngle={3} stroke="none" cornerRadius={3}>
                {regionRevenue.map((region) => <Cell key={region.name} fill={region.color} />)}
              </Pie>
              <Tooltip formatter={(value) => [`$${Number(value).toFixed(2)}M`, "Revenue"]} contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 10, fontSize: 11 }} />
            </PieChart>
          </ResponsiveContainer>
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center"><span className="text-[20px] font-semibold tracking-[-0.04em] text-[#17233d]">$8.42M</span><span className="mt-0.5 text-[9px] text-slate-400">total revenue</span></div>
        </div>
        <div className="grid w-full grid-cols-2 gap-x-4 gap-y-3 sm:max-w-[220px] sm:grid-cols-1 lg:max-w-none lg:grid-cols-2 xl:max-w-[180px] xl:grid-cols-1">
          {regionRevenue.map((region) => <div key={region.name} className="flex min-w-0 items-center gap-2"><span className="size-2 shrink-0 rounded-[3px]" style={{ backgroundColor: region.color }} /><span className="min-w-0 flex-1 truncate text-[10px] text-slate-500">{region.name}</span><span className="text-[10px] font-semibold text-slate-700">{region.share}%</span></div>)}
        </div>
      </div>
      <div className="mt-2 border-t border-slate-100 pt-3 text-[10px] text-slate-400">West remains the largest revenue contributor</div>
    </CardContent>
  </Card>;
}
