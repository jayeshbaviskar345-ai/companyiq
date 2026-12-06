"use client";

import { useMemo, useState } from "react";
import { ArrowDownToLine, CalendarRange, ChevronDown, Database, Download, Info, LineChart, TrendingUp } from "lucide-react";
import { BarChart3 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  CustomerSegmentChart, ExpenseBreakdownChart, GrossMarginChart, MonthlyRevenueChart,
  NetProfitChart, RegionalContributionChart, RegionalPerformanceChart, RevenueExpensesChart,
  RevenueGrowthChart, RevenueTrendChart,
} from "@/components/analytics/analytics-charts";
import { sampleDatasets, datasetPreviews } from "@/lib/dataset-data";
import {
  analyticsDatasetId, analyticsDatasetName, customerSegments, customerSummary, expenseCategories,
  formatMoney, getPreviousRangePoints, getRangePoints, productAnalytics, regionAnalytics, sumBy,
  type AnalyticsDateRange,
} from "@/lib/analytics-data";

type Kpi = { label: string; value: string; change: string; previous: string; trend: number[]; positive: boolean };
const rangeLabels: Record<AnalyticsDateRange, string> = { "90D": "Last 90 days", "6M": "Last 6 months", YTD: "Year to date", "12M": "Last 12 months" };

export function AnalyticsPage() {
  const [datasetId, setDatasetId] = useState(analyticsDatasetId);
  const [range, setRange] = useState<AnalyticsDateRange>("YTD");
  const [compare, setCompare] = useState(true);
  const [exportNotice, setExportNotice] = useState("");
  const dataset = sampleDatasets.find((item) => item.id === datasetId) ?? sampleDatasets[0];
  const preview = datasetPreviews[datasetId];
  const columns = preview?.columns.map((column) => column.name) ?? [];
  const hasSalesColumns = datasetId === analyticsDatasetId && columns.includes("Net Sales") && columns.includes("Order Date");
  const monthData = useMemo(() => getRangePoints(range), [range]);
  const previousData = useMemo(() => getPreviousRangePoints(range), [range]);
  const revenueK = sumBy(monthData, (item) => item.revenue);
  const previousRevenueK = sumBy(monthData, (item) => item.priorRevenue);
  const profitK = sumBy(monthData, (item) => item.profit);
  const previousProfitK = sumBy(monthData, (item) => item.priorProfit);
  const expensesK = sumBy(monthData, (item) => item.expenses);
  const orders = sumBy(monthData, (item) => item.orders);
  const priorOrders = Math.round(orders / 1.077);
  const revenueGrowth = previousRevenueK ? ((revenueK - previousRevenueK) / previousRevenueK) * 100 : 0;
  const averageMargin = sumBy(monthData, (item) => item.grossMargin) / Math.max(monthData.length, 1);
  const revenueChange = pctChange(revenueK, previousRevenueK);
  const profitChange = pctChange(profitK, previousProfitK);
  const averageOrder = orders ? (revenueK * 1000) / orders : 0;
  const priorAverageOrder = priorOrders ? (previousRevenueK * 1000) / priorOrders : 0;
  const growthTrend = monthData.map((point) => point.revenueGrowth);
  const kpis: Kpi[] = [
    { label: "Total Revenue", value: formatMoney(revenueK * 1000, true), change: `${signed(revenueChange)}%`, previous: `vs ${formatMoney(previousRevenueK * 1000, true)} prior`, trend: monthData.map((point) => point.revenue), positive: revenueChange >= 0 },
    { label: "Net Profit", value: formatMoney(profitK * 1000, true), change: `${signed(profitChange)}%`, previous: `vs ${formatMoney(previousProfitK * 1000, true)} prior`, trend: monthData.map((point) => point.profit), positive: profitChange >= 0 },
    { label: "Gross Profit Margin", value: `${averageMargin.toFixed(1)}%`, change: "+1.3 pts", previous: `vs ${(averageMargin - 1.3).toFixed(1)}% prior`, trend: monthData.map((point) => point.grossMargin), positive: true },
    { label: "Total Orders", value: orders.toLocaleString("en-US"), change: `${signed(pctChange(orders, priorOrders))}%`, previous: `vs ${priorOrders.toLocaleString("en-US")} prior`, trend: monthData.map((point) => point.orders), positive: true },
    { label: "Average Order Value", value: formatMoney(averageOrder), change: `${signed(pctChange(averageOrder, priorAverageOrder))}%`, previous: `vs ${formatMoney(priorAverageOrder)} prior`, trend: monthData.map((point) => (point.revenue * 1000) / point.orders), positive: averageOrder >= priorAverageOrder },
    { label: "Revenue Growth", value: `${revenueGrowth.toFixed(1)}%`, change: "+2.4 pts", previous: `vs ${(revenueGrowth - 2.4).toFixed(1)}% prior`, trend: growthTrend, positive: true },
  ];

  const scaleByRevenue = revenueK / 8420;
  const filteredExpenses = expenseCategories.map((item) => ({ ...item, value: Math.round(item.value * (expensesK / 5080)) }));
  const filteredRegions = regionAnalytics.map((item) => ({ ...item, revenue: Math.round(item.revenue * scaleByRevenue), profit: Math.round(item.profit * (profitK / 1260)) }));
  const filteredProducts = productAnalytics.map((item) => ({ ...item, revenue: Math.round(item.revenue * scaleByRevenue), profit: Math.round(item.profit * (profitK / 1260)), unitsSold: Math.round(item.unitsSold * (orders / 8420)) }));
  const filteredSegments = customerSegments.map((item) => ({ ...item, customers: Math.round(item.customers * (orders / 8420)) }));
  const periodPoints = monthData.map((point, index) => ({ ...point, priorRevenue: previousData[index]?.revenue ?? point.priorRevenue }));

  function exportData() {
    if (!hasSalesColumns) return;
    const header = "Month,Revenue USD,Previous revenue USD,Expenses USD,Net profit USD,Gross margin %,Orders,Revenue growth %";
    const rows = periodPoints.map((point) => [point.month, point.revenue * 1000, point.priorRevenue * 1000, point.expenses * 1000, point.profit * 1000, point.grossMargin, point.orders, point.revenueGrowth].join(","));
    const blob = new Blob([[header, ...rows].join("\n")], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `companyiq-analytics-${datasetId}-${range.toLowerCase()}.csv`;
    link.click();
    URL.revokeObjectURL(url);
    setExportNotice(`CSV exported for ${dataset.name} · ${rangeLabels[range]}.`);
  }

  return <div className="mx-auto w-full max-w-[1440px] space-y-5">
    <section className="flex flex-col justify-between gap-4 xl:flex-row xl:items-end">
      <div><div className="mb-2 flex items-center gap-2 text-[10px] font-semibold tracking-[0.13em] text-slate-400 uppercase"><BarChart3 aria-hidden="true" className="size-3.5 text-[#526de5]" />Performance analytics</div><h2 className="text-[25px] font-semibold tracking-[-0.045em] text-[#17233d] sm:text-[28px]">Business Analytics</h2><p className="mt-1.5 text-[12px] text-slate-500">Explore business performance, identify trends and understand key metrics.</p></div>
      <div className="grid gap-2 sm:grid-cols-[minmax(180px,1fr)_minmax(145px,0.8fr)_auto_auto]">
        <label className="block"><span className="mb-1 block text-[9px] font-semibold tracking-[0.08em] text-slate-400 uppercase">Dataset</span><span className="relative block"><Database aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-3.5 -translate-y-1/2 text-slate-400" /><select aria-label="Select analytics dataset" value={datasetId} onChange={(event) => { setDatasetId(event.currentTarget.value); setExportNotice(""); }} className="h-10 w-full appearance-none rounded-lg border border-slate-200 bg-white pr-8 pl-9 text-[11px] font-medium text-slate-700 outline-none focus:border-[#a5b0ee] focus:ring-2 focus:ring-[#eef1ff]">{sampleDatasets.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select><ChevronDown aria-hidden="true" className="pointer-events-none absolute top-1/2 right-3 size-3.5 -translate-y-1/2 text-slate-400" /></span></label>
        <label className="block"><span className="mb-1 block text-[9px] font-semibold tracking-[0.08em] text-slate-400 uppercase">Date range</span><span className="relative block"><CalendarRange aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-3.5 -translate-y-1/2 text-slate-400" /><select aria-label="Select analytics date range" value={range} onChange={(event) => setRange(event.currentTarget.value as AnalyticsDateRange)} className="h-10 w-full appearance-none rounded-lg border border-slate-200 bg-white pr-8 pl-9 text-[11px] font-medium text-slate-700 outline-none focus:border-[#a5b0ee] focus:ring-2 focus:ring-[#eef1ff]">{(Object.keys(rangeLabels) as AnalyticsDateRange[]).map((key) => <option key={key} value={key}>{rangeLabels[key]}</option>)}</select><ChevronDown aria-hidden="true" className="pointer-events-none absolute top-1/2 right-3 size-3.5 -translate-y-1/2 text-slate-400" /></span></label>
        <button type="button" role="switch" aria-checked={compare} onClick={() => setCompare((value) => !value)} className="mt-4 inline-flex h-10 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-[10px] font-medium text-slate-600"><span className={`relative h-4 w-7 rounded-full transition ${compare ? "bg-[#526de5]" : "bg-slate-300"}`}><span className={`absolute top-0.5 size-3 rounded-full bg-white transition ${compare ? "left-3.5" : "left-0.5"}`} /></span>Compare periods</button>
        <Button type="button" onClick={exportData} disabled={!hasSalesColumns} className="mt-4 h-10 bg-[#526de5] px-3 text-[10px] hover:bg-[#425bd1] disabled:cursor-not-allowed disabled:opacity-50"><Download aria-hidden="true" className="size-3.5" />Export</Button>
      </div>
    </section>

    <div className="flex flex-col gap-2 rounded-xl border border-[#e0e6fb] bg-[#f7f8ff] px-3.5 py-3 sm:flex-row sm:items-center sm:justify-between"><div className="flex items-start gap-2.5"><Info aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-[#526de5]" /><p className="text-[10px] leading-4 text-slate-600"><strong className="font-semibold text-slate-700">Demonstration analytics.</strong> Illustrative mock business metrics for <strong className="font-semibold text-slate-700">{dataset.name}</strong>; no live data has been analyzed.</p></div><span className="w-fit shrink-0 rounded-full border border-[#dfe5fb] bg-white px-2.5 py-1 text-[9px] font-medium text-[#526de5]">Sample data</span></div>
    {exportNotice && <div role="status" aria-live="polite" className="rounded-lg border border-emerald-100 bg-emerald-50 px-3 py-2 text-[10px] text-emerald-800">{exportNotice}</div>}

    {!hasSalesColumns ? <DatasetCompatibilityNotice datasetName={dataset.name} columns={columns} /> : <>
      <section aria-label="Business analytics key performance indicators" className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">{kpis.map((metric) => <MetricCard key={metric.label} metric={metric} />)}</section>
      <section className="flex items-center justify-between gap-3"><div><h3 className="text-sm font-semibold text-[#17233d]">Revenue analysis</h3><p className="mt-1 text-[10px] text-slate-400">{rangeLabels[range]} · current dataset period: {monthData[0]?.month}–{monthData.at(-1)?.month} 2026</p></div><span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[9px] text-slate-500"><TrendingUp aria-hidden="true" className="size-3 text-emerald-600" />{revenueGrowth.toFixed(1)}% vs previous period</span></section>
      <section className="grid grid-cols-1 gap-3 xl:grid-cols-2"><RevenueTrendChart data={periodPoints} compare={compare} /><MonthlyRevenueChart data={periodPoints} /><RevenueGrowthChart data={monthData} /></section>
      <section><SectionHeading title="Profitability analysis" detail="Revenue, operating costs and margin quality" /><div className="mt-3 grid grid-cols-1 gap-3 xl:grid-cols-2"><RevenueExpensesChart data={monthData} /><NetProfitChart data={monthData} /><GrossMarginChart data={monthData} /><ExpenseBreakdownChart items={filteredExpenses} /></div></section>
      <section><SectionHeading title="Product performance" detail="Ranked by revenue · strongest and softest movers" /><ProductTable products={filteredProducts} /></section>
      <section><SectionHeading title="Regional performance" detail="Revenue contribution and profitability by market" /><div className="mt-3 grid grid-cols-1 gap-3 xl:grid-cols-2"><RegionalPerformanceChart items={filteredRegions} /><div className="grid gap-3 lg:grid-cols-2 xl:grid-cols-1 2xl:grid-cols-2"><RegionalContributionChart items={filteredRegions} /><RegionTable regions={filteredRegions} /></div></div></section>
      <section><SectionHeading title="Customer analytics" detail="Customer mix and value in the selected demonstration period" /><div className="mt-3 grid grid-cols-1 gap-3 xl:grid-cols-3"><CustomerMetric label="Total customers" value={Math.round(customerSummary.totalCustomers * (orders / 8420)).toLocaleString("en-US")} detail={`${customerSummary.newCustomers.toLocaleString("en-US")} new · ${customerSummary.returningCustomers.toLocaleString("en-US")} returning (12M)`} /><CustomerMetric label="New vs returning" value={`${((customerSummary.newCustomers / (customerSummary.newCustomers + customerSummary.returningCustomers)) * 100).toFixed(0)}% / ${((customerSummary.returningCustomers / (customerSummary.newCustomers + customerSummary.returningCustomers)) * 100).toFixed(0)}%`} detail="New customer share / returning customer share" /><CustomerMetric label="Average customer value" value={formatMoney(customerSummary.averageCustomerValue)} detail="Trailing 12-month value per customer" /><div className="xl:col-span-3"><CustomerSegmentChart items={filteredSegments} /></div></div></section>
      <p className="flex items-start gap-2 pb-1 text-[9px] leading-4 text-slate-400"><Info aria-hidden="true" className="mt-0.5 size-3 shrink-0" />Illustrative data is derived from the Sales_2026.csv demonstration schema. Real analytics should only be shown when a connected dataset or API provides compatible fields.</p>
    </>}
  </div>;
}

function pctChange(current: number, previous: number) { return previous ? ((current - previous) / previous) * 100 : 0; }
function signed(value: number) { return `${value >= 0 ? "+" : ""}${value.toFixed(1)}`; }

function MetricCard({ metric }: { metric: Kpi }) {
  const points = metric.trend;
  const min = Math.min(...points), max = Math.max(...points), span = Math.max(max - min, 1);
  const polyline = points.map((point, index) => `${(index / Math.max(points.length - 1, 1)) * 100},${28 - ((point - min) / span) * 23}`).join(" ");
  return <Card className="border-slate-200/80 p-3.5 shadow-[0_2px_9px_rgba(24,39,75,0.03)] transition-shadow hover:shadow-[0_5px_18px_rgba(24,39,75,0.055)]"><div className="flex items-start justify-between gap-2"><div className="min-w-0"><p className="text-[10px] font-medium text-slate-500">{metric.label}</p><p className="mt-2 text-[21px] font-semibold tabular-nums tracking-[-0.045em] text-[#17233d]">{metric.value}</p></div><svg className="mt-2 h-8 w-16 shrink-0 overflow-visible" viewBox="0 0 100 32" aria-hidden="true"><polyline points={polyline} fill="none" stroke={metric.positive ? "#35a59a" : "#d39246"} strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" /></svg></div><div className="mt-2 flex items-center gap-1.5 text-[9px]"><span className={`font-semibold ${metric.positive ? "text-emerald-700" : "text-rose-700"}`}>{metric.change}</span><span className="truncate text-slate-400">{metric.previous}</span></div><div className="mt-2.5 border-t border-slate-100 pt-2 text-[8px] text-slate-400">Demonstration metric</div></Card>;
}

function SectionHeading({ title, detail }: { title: string; detail: string }) { return <div className="flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between"><h3 className="text-sm font-semibold text-[#17233d]">{title}</h3><p className="text-[10px] text-slate-400">{detail}</p></div>; }

function ProductTable({ products }: { products: typeof productAnalytics }) {
  return <Card className="mt-3 overflow-hidden border-slate-200/80 shadow-[0_2px_10px_rgba(24,39,75,0.035)]"><CardContent className="p-0"><div className="overflow-x-auto"><table className="w-full min-w-[760px] border-collapse text-left"><thead className="bg-slate-50/80 text-[9px] font-semibold tracking-wide text-slate-400 uppercase"><tr>{["Product name", "Units sold", "Revenue", "Profit", "Profit margin", "Performance status"].map((heading) => <th key={heading} className="px-4 py-3">{heading}</th>)}</tr></thead><tbody>{products.map((item) => <tr key={item.name} className="border-t border-slate-100 text-[10px] hover:bg-slate-50/50"><td className="px-4 py-3 font-medium text-slate-800">{item.name}</td><td className="px-4 py-3 tabular-nums text-slate-600">{item.unitsSold.toLocaleString("en-US")}</td><td className="px-4 py-3 tabular-nums font-medium text-slate-700">{formatMoney(item.revenue)}</td><td className="px-4 py-3 tabular-nums text-slate-600">{formatMoney(item.profit)}</td><td className="px-4 py-3 tabular-nums text-slate-600">{item.margin.toFixed(1)}%</td><td className="px-4 py-3"><span className={`rounded-full px-2 py-1 text-[8px] font-medium ${item.status === "Top performer" ? "bg-emerald-50 text-emerald-700" : item.status === "Needs attention" ? "bg-amber-50 text-amber-700" : "bg-slate-100 text-slate-600"}`}>{item.status}</span></td></tr>)}</tbody></table></div><div className="flex flex-wrap items-center gap-4 border-t border-slate-100 px-4 py-3 text-[9px] text-slate-500"><span>Top performer = above-average revenue growth and margin</span><span className="text-amber-700">Needs attention = declining sales or margin</span></div></CardContent></Card>;
}

function RegionTable({ regions }: { regions: typeof regionAnalytics }) {
  return <Card className="border-slate-200/80 shadow-[0_2px_10px_rgba(24,39,75,0.035)]"><CardContent className="p-4 sm:p-5"><h3 className="text-[12px] font-semibold text-[#17233d]">Region comparison</h3><p className="mt-1 text-[10px] text-slate-400">Sales and profit · USD thousands</p><div className="mt-3 divide-y divide-slate-100">{regions.map((region) => <div key={region.name} className="grid grid-cols-[1fr_auto_auto] items-center gap-3 py-2 text-[10px]"><span className="flex items-center gap-2 text-slate-600"><i className="size-2 rounded-sm" style={{ background: region.color }} />{region.name}</span><span className="tabular-nums font-medium text-slate-700">${region.revenue.toLocaleString("en-US")}K</span><span className="tabular-nums text-slate-500">${region.profit.toLocaleString("en-US")}K</span></div>)}</div><div className="mt-2 grid grid-cols-[1fr_auto_auto] gap-3 border-t border-slate-100 pt-2 text-[8px] font-medium text-slate-400"><span>Region</span><span>Revenue</span><span>Profit</span></div></CardContent></Card>;
}

function CustomerMetric({ label, value, detail }: { label: string; value: string; detail: string }) {
  return <Card className="border-slate-200/80 p-4 shadow-[0_2px_10px_rgba(24,39,75,0.035)]"><p className="text-[10px] font-medium text-slate-500">{label}</p><p className="mt-2 text-xl font-semibold tracking-tight text-[#17233d]">{value}</p><p className="mt-1 text-[9px] leading-4 text-slate-400">{detail}</p></Card>;
}

function DatasetCompatibilityNotice({ datasetName, columns }: { datasetName: string; columns: string[] }) {
  return <Card className="border-slate-200/80 shadow-[0_2px_10px_rgba(24,39,75,0.035)]"><CardContent className="p-6 sm:p-8"><div className="mx-auto max-w-2xl text-center"><span className="mx-auto grid size-11 place-items-center rounded-xl bg-[#eef1ff] text-[#526de5]"><LineChart aria-hidden="true" className="size-5" /></span><h3 className="mt-4 text-base font-semibold text-[#17233d]">Business sales metrics aren’t available for this dataset</h3><p className="mt-2 text-xs leading-5 text-slate-500">“{datasetName}” does not contain the required demonstration fields for the full sales analytics view. CompanyIQ won’t invent revenue, profit or order KPIs from unrelated columns.</p><p className="mt-4 text-[10px] font-semibold text-slate-600">Detected columns</p><div className="mt-2 flex flex-wrap justify-center gap-1.5">{columns.map((column) => <span key={column} className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[9px] text-slate-500">{column}</span>)}</div><p className="mt-4 text-[10px] text-slate-400">Select Sales_2026.csv for the complete demonstration analytics dashboard. Future data adapters can map metrics dynamically from available columns.</p></div></CardContent></Card>;
}
