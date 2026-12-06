import { ArrowDownToLine, CalendarDays, ChevronDown, Database, Sparkles } from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { ProfitExpensesChart, RegionRevenueChart, RevenueTrendChart } from "@/components/dashboard/dashboard-charts";
import { SampleInsightsPanel, RecentActivityPanel } from "@/components/dashboard/insights-activity";
import { KpiCard } from "@/components/dashboard/kpi-card";
import { ProductPerformanceTable } from "@/components/dashboard/product-performance-table";
import { kpiMetrics } from "@/lib/dashboard-data";

export function DashboardOverview() {
  return <div className="mx-auto w-full max-w-[1440px] space-y-6">
    <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div>
        <div className="mb-2 flex items-center gap-2"><p className="text-[10px] font-semibold tracking-[0.13em] text-slate-400 uppercase">FY 2025 · Fourth quarter</p><span className="size-1 rounded-full bg-slate-300" /><span className="text-[10px] font-medium text-emerald-700">All systems healthy</span></div>
        <h2 className="text-[25px] font-semibold tracking-[-0.045em] text-[#17233d] sm:text-[28px]">Good morning, Jayesh<span className="text-[#526de5]">.</span></h2>
        <p className="mt-1.5 text-[12px] text-slate-500">Here’s what’s happening across <strong className="font-semibold text-slate-700">Luma Living</strong> this quarter.</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="outline" size="sm" className="h-9 gap-2 border-slate-200 bg-white text-[11px] text-slate-600"><CalendarDays className="size-3.5 text-slate-400" />Last 90 days<ChevronDown className="size-3 text-slate-400" /></Button>
        <Button variant="outline" size="sm" className="h-9 gap-2 border-slate-200 bg-white text-[11px] text-slate-600" asChild><Link href="/reports"><ArrowDownToLine className="size-3.5" />Export report</Link></Button>
      </div>
    </section>

    <section aria-label="Key performance indicators" className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {kpiMetrics.map((metric) => <KpiCard key={metric.id} metric={metric} />)}
    </section>

    <section aria-label="Business analytics" className="grid grid-cols-1 gap-4 xl:grid-cols-12">
      <div className="xl:col-span-8"><RevenueTrendChart /></div>
      <div className="xl:col-span-4"><RegionRevenueChart /></div>
    </section>

    <section aria-label="Profit and product performance" className="grid grid-cols-1 gap-4 xl:grid-cols-2">
      <ProfitExpensesChart />
      <ProductPerformanceTable />
    </section>

    <section aria-label="Business insights and recent activity" className="grid grid-cols-1 gap-4 xl:grid-cols-7">
      <div className="xl:col-span-4"><SampleInsightsPanel /></div>
      <div className="xl:col-span-3"><RecentActivityPanel /></div>
    </section>

    <div className="flex items-center justify-between gap-4 rounded-xl border border-slate-200/70 bg-white/70 px-4 py-3 text-[10px] text-slate-500">
      <div className="flex items-center gap-2"><span className="grid size-6 place-items-center rounded-md bg-[#eef1ff] text-[#526de5]"><Database className="size-3" /></span><span>Based on <strong className="font-semibold text-slate-700">Luma_Living_FY25.xlsx</strong><span className="hidden sm:inline"> · 8,420 records · refreshed today</span></span></div>
      <Link href="/data-sources" className="inline-flex shrink-0 items-center gap-1 font-medium text-[#526de5] transition hover:text-[#344cb8]">Dataset details <Sparkles className="size-3" /></Link>
    </div>
  </div>;
}
