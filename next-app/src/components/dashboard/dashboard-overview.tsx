"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRight, BarChart3, Database, FileText, LoaderCircle, RefreshCw, TriangleAlert, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { companyIqFetch, type DatasetListResponse, type DatasetMetadata } from "@/lib/ai-analyst";

type AnalysisResponse = {
  original_filename: string;
  analyzed_at: string;
  scope: { total_rows: number; analyzed_rows: number; total_columns: number; date_column: string | null };
  classification: { likely_category: string; category_confidence: number; measure_columns: string[]; dimension_columns: string[]; time_columns: string[] };
  kpis: Array<{ name: string; value: number; unit: string | null; explanation: string; source_columns: string[] }>;
  time_trends: Array<{ time_column: string; metric_column: string; aggregation: string; frequency: string; latest_change_percent: number | null; points: Array<{ period: string; value: number }> }>;
};
type InsightsResponse = { findings: Array<{ title: string; category: string; severity: string; explanation: string; evidence: string[] }> };

export function DashboardOverview() {
  const [datasets, setDatasets] = useState<DatasetMetadata[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [insights, setInsights] = useState<InsightsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load(id: string) {
    if (!id) return;
    setLoading(true); setError(null);
    try {
      const [eda, business] = await Promise.all([
        companyIqFetch<AnalysisResponse>(`datasets/${id}/analysis`),
        companyIqFetch<InsightsResponse>(`datasets/${id}/business-insights`),
      ]);
      setAnalysis(eda); setInsights(business);
    } catch (cause) {
      setAnalysis(null); setInsights(null); setError(cause instanceof Error ? cause.message : "Live analysis could not be loaded.");
    } finally { setLoading(false); }
  }

  useEffect(() => {
    companyIqFetch<DatasetListResponse>("datasets")
      .then((result) => { setDatasets(result.items); const first = result.items[0]?.dataset_id ?? ""; setDatasetId(first); if (first) void load(first); else setLoading(false); })
      .catch((cause) => { setError(cause instanceof Error ? cause.message : "The CompanyIQ API could not be reached."); setLoading(false); });
  }, []);

  const maxTrend = useMemo(() => Math.max(...(analysis?.time_trends.flatMap((trend) => trend.points.map((point) => point.value)) ?? [1]), 1), [analysis]);
  const primaryKpis = analysis?.kpis.slice(0, 4) ?? [];

  return <div className="mx-auto w-full max-w-[1440px] space-y-5">
    <section className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
      <div><div className="mb-2 flex items-center gap-2 text-[10px] font-semibold tracking-[0.13em] text-slate-400 uppercase"><BarChart3 className="size-3.5 text-[#526de5]" />Live executive workspace</div><h2 className="text-[25px] font-semibold tracking-[-0.045em] text-[#17233d] sm:text-[28px]">Dataset overview</h2><p className="mt-1.5 text-[12px] text-slate-500">Upload a file, select a dataset, and review evidence-backed business analysis.</p></div>
      <div className="flex flex-wrap items-center gap-2"><label className="min-w-[230px]"><span className="sr-only">Select overview dataset</span><select aria-label="Select overview dataset" value={datasetId} onChange={(event) => { setDatasetId(event.target.value); void load(event.target.value); }} disabled={!datasets.length || loading} className="h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-[11px] text-slate-700 outline-none focus:border-[#a5b0ee]"><option value="">{datasets.length ? "Select dataset" : "No uploaded datasets"}</option>{datasets.map((dataset) => <option key={dataset.dataset_id} value={dataset.dataset_id}>{dataset.original_filename}</option>)}</select></label><Button type="button" variant="outline" size="sm" onClick={() => void load(datasetId)} disabled={!datasetId || loading} className="h-9 text-[10px]"><RefreshCw className="size-3.5" />Refresh</Button></div>
    </section>

    {error && <div role="alert" className="flex items-start gap-2 rounded-xl border border-rose-100 bg-rose-50 px-3.5 py-3 text-[11px] text-rose-700"><TriangleAlert className="mt-0.5 size-3.5 shrink-0" />{error}</div>}
    {loading && <div className="flex items-center justify-center gap-2 py-20 text-xs text-slate-400"><LoaderCircle className="size-4 animate-spin text-[#526de5]" />Calculating live analysis…</div>}
    {!loading && !error && !datasets.length && <EmptyOverview />}
    {!loading && analysis && <>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-xl border border-[#e0e6fb] bg-[#f7f8ff] px-4 py-3 text-[10px] text-slate-600"><span><strong className="font-semibold text-slate-700">Live dataset:</strong> {analysis.original_filename}</span><span>{analysis.scope.analyzed_rows.toLocaleString()} analyzed rows</span><span>{analysis.scope.total_columns} columns</span><span>Category: {analysis.classification.likely_category} ({(analysis.classification.category_confidence * 100).toFixed(0)}% confidence)</span></div>
      <section aria-label="Live key performance indicators" className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">{primaryKpis.map((kpi) => <Card key={kpi.name} className="border-slate-200/80 p-4"><p className="text-[10px] font-medium text-slate-500">{kpi.name}</p><p className="mt-2 text-[23px] font-semibold tabular-nums text-[#17233d]">{kpi.value.toLocaleString()} {kpi.unit ?? ""}</p><p className="mt-1 line-clamp-2 text-[9px] leading-4 text-slate-400">{kpi.explanation}</p><p className="mt-2 text-[9px] text-slate-400">Source: {kpi.source_columns.join(", ")}</p></Card>)}</section>
      <section className="grid grid-cols-1 gap-4 xl:grid-cols-2"><Card className="border-slate-200/80 p-5"><div className="flex items-end justify-between"><div><h3 className="text-sm font-semibold text-[#17233d]">Observed trends</h3><p className="mt-1 text-[10px] text-slate-400">Calculated from the selected dataset</p></div><Link href="/analytics" className="text-[10px] font-medium text-[#526de5]">Open full analytics <ArrowRight className="inline size-3" /></Link></div><div className="mt-5 space-y-5">{analysis.time_trends.slice(0, 3).map((trend) => <div key={`${trend.time_column}-${trend.metric_column}`}><div className="flex items-center justify-between text-[10px]"><span className="font-medium text-slate-700">{trend.metric_column} by {trend.time_column}</span><span className="text-slate-400">{trend.latest_change_percent == null ? "No comparison" : `${trend.latest_change_percent.toFixed(1)}% latest change`}</span></div><div className="mt-2 flex h-16 items-end gap-1 border-b border-l border-slate-200 px-2 pb-1">{trend.points.slice(-18).map((point) => <div key={`${point.period}-${point.value}`} title={`${point.period}: ${point.value.toLocaleString()}`} className="min-w-1 flex-1 rounded-t bg-[#526de5]" style={{ height: `${Math.max(5, (point.value / maxTrend) * 100)}%` }} />)}</div></div>)}</div></Card><Card className="border-slate-200/80"><div className="border-b border-slate-100 px-5 py-4"><h3 className="text-sm font-semibold text-[#17233d]">Business findings</h3><p className="mt-1 text-[10px] text-slate-400">Evidence-backed patterns from the selected dataset</p></div><div className="divide-y divide-slate-100">{insights?.findings?.slice(0, 4).map((finding) => <div key={finding.title} className="px-5 py-3.5"><div className="flex gap-2"><span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-1 text-[9px] font-medium text-slate-600">{finding.category}</span><span className="text-[9px] text-slate-400">{finding.severity}</span></div><h4 className="mt-2 text-[11px] font-semibold text-slate-700">{finding.title}</h4><p className="mt-1 text-[10px] leading-4 text-slate-500">{finding.explanation}</p></div>) ?? <p className="px-5 py-10 text-center text-xs text-slate-400">No findings returned.</p>}</div></Card></section>
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200/70 bg-white px-4 py-3 text-[10px] text-slate-500"><span className="inline-flex items-center gap-2"><Database className="size-3.5 text-[#526de5]" />All values above come from {analysis.original_filename}; no sample metrics are substituted.</span><span className="flex gap-3"><Link href="/data-quality" className="font-medium text-[#526de5]">Data quality</Link><Link href="/ai-analyst" className="font-medium text-[#526de5]">Ask AI Analyst</Link><Link href="/reports" className="font-medium text-[#526de5]">Generate report</Link></span></div>
    </>}
  </div>;
}

function EmptyOverview() { return <Card className="border-slate-200/80 px-6 py-16 text-center"><Upload className="mx-auto size-7 text-[#526de5]" /><h3 className="mt-3 text-sm font-semibold text-[#17233d]">Upload a dataset to begin</h3><p className="mx-auto mt-1 max-w-md text-xs leading-5 text-slate-500">CompanyIQ will calculate KPIs, quality findings, trends, business insights, AI answers, and PDF reports from your uploaded file.</p><Button asChild className="mt-5 h-9 bg-[#526de5] text-[11px] hover:bg-[#425bd1]"><Link href="/data-sources"><FileText className="size-3.5" />Open Data Sources</Link></Button></Card>; }
