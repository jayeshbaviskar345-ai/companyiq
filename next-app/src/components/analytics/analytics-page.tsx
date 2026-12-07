"use client";

import { useEffect, useMemo, useState } from "react";
import { BarChart3, Database, Download, LoaderCircle, RefreshCw, TrendingUp, TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { companyIqFetch, type DatasetListResponse, type DatasetMetadata } from "@/lib/ai-analyst";
import { LiveChartGrid, type LiveChart } from "@/components/analytics/live-chart-grid";

type AnalysisResponse = {
  original_filename: string;
  analyzed_at: string;
  scope: { total_rows: number; analyzed_rows: number; total_columns: number; date_column: string | null };
  classification: { likely_category: string; category_confidence: number; measure_columns: string[]; dimension_columns: string[]; time_columns: string[] };
  kpis: Array<{ name: string; value: number; unit: string | null; formula: string; source_columns: string[]; explanation: string; kind: string }>;
  unavailable_kpis: Array<{ name: string; reason: string; required_columns: string[] }>;
  time_trends: Array<{ time_column: string; metric_column: string; aggregation: string; frequency: string; latest_change_percent: number | null; points: Array<{ period: string; value: number }> }>;
  patterns: Array<{ title: string; explanation: string; source_columns: string[]; metrics: Record<string, string | number | boolean | null> }>;
  analysis_notes: string[];
};

type InsightsResponse = { findings: Array<{ title: string; category: string; severity: string; explanation: string; evidence: string[]; source_columns: string[] }> };
type ChartsResponse = { charts: LiveChart[]; notes: string[] };

export function AnalyticsPage() {
  const [datasets, setDatasets] = useState<DatasetMetadata[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [insights, setInsights] = useState<InsightsResponse | null>(null);
  const [charts, setCharts] = useState<LiveChart[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function loadAnalysis(id: string) {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const [eda, business, chartResponse] = await Promise.all([
        companyIqFetch<AnalysisResponse>(`datasets/${id}/analysis`),
        companyIqFetch<InsightsResponse>(`datasets/${id}/business-insights`),
        companyIqFetch<ChartsResponse>(`datasets/${id}/charts?max_charts=12&max_categories=10&max_data_points=300`),
      ]);
      setAnalysis(eda);
      setInsights(business);
      setCharts(chartResponse.charts);
    } catch (cause) {
      setAnalysis(null);
      setInsights(null);
      setCharts([]);
      setError(cause instanceof Error ? cause.message : "Live analytics could not be loaded.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    companyIqFetch<DatasetListResponse>("datasets")
      .then((result) => {
        setDatasets(result.items);
        const first = result.items[0]?.dataset_id ?? "";
        setDatasetId(first);
        if (first) void loadAnalysis(first); else setLoading(false);
      })
      .catch((cause) => { setError(cause instanceof Error ? cause.message : "Datasets could not be loaded."); setLoading(false); });
  }, []);

  const selected = datasets.find((item) => item.dataset_id === datasetId);
  const maxTrend = useMemo(() => Math.max(...(analysis?.time_trends.flatMap((trend) => trend.points.map((point) => point.value)) ?? [1]), 1), [analysis]);

  function exportKpis() {
    if (!analysis) return;
    const rows = ["KPI,Value,Unit,Source columns", ...analysis.kpis.map((kpi) => [kpi.name, kpi.value, kpi.unit ?? "", kpi.source_columns.join(" | ")].map(csv).join(","))];
    const url = URL.createObjectURL(new Blob([rows.join("\n")], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a"); link.href = url; link.download = `companyiq-kpis-${analysis.original_filename}.csv`; link.click(); URL.revokeObjectURL(url);
  }

  return <div className="mx-auto w-full max-w-[1440px] space-y-5">
    <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end"><div><div className="mb-2 flex items-center gap-2 text-[10px] font-semibold tracking-[0.13em] text-slate-400 uppercase"><BarChart3 className="size-3.5 text-[#526de5]" />Performance analytics</div><h2 className="text-[25px] font-semibold tracking-[-0.045em] text-[#17233d] sm:text-[28px]">Business Analytics</h2><p className="mt-1.5 text-[12px] text-slate-500">Explore KPIs, trends, patterns, and business findings calculated from real uploaded data.</p></div><div className="flex flex-wrap items-end gap-2"><label className="block min-w-[230px]"><span className="mb-1 block text-[9px] font-semibold tracking-[0.08em] text-slate-400 uppercase">Dataset</span><select aria-label="Select analytics dataset" value={datasetId} onChange={(event) => { setDatasetId(event.target.value); void loadAnalysis(event.target.value); }} disabled={datasets.length === 0 || loading} className="h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-[11px] text-slate-700 outline-none focus:border-[#a5b0ee]">{datasets.length === 0 ? <option value="">No uploaded datasets</option> : datasets.map((dataset) => <option key={dataset.dataset_id} value={dataset.dataset_id}>{dataset.original_filename}</option>)}</select></label><Button type="button" onClick={() => void loadAnalysis(datasetId)} disabled={!datasetId || loading} className="h-10 bg-[#526de5] text-[10px] hover:bg-[#425bd1]"><RefreshCw className="size-3.5" />Refresh</Button><Button type="button" onClick={exportKpis} disabled={!analysis} variant="outline" className="h-10 text-[10px]"><Download className="size-3.5" />Export KPIs</Button></div></section>
    {error && <div role="alert" className="flex items-start gap-2 rounded-xl border border-rose-100 bg-rose-50 px-3.5 py-3 text-[11px] text-rose-700"><TriangleAlert className="mt-0.5 size-3.5 shrink-0" />{error}</div>}
    {loading && <div className="flex items-center justify-center gap-2 py-20 text-xs text-slate-400"><LoaderCircle className="size-4 animate-spin text-[#526de5]" />Calculating live analytics…</div>}
    {!loading && !error && !analysis && <Card className="px-6 py-16 text-center"><Database className="mx-auto size-7 text-slate-300" /><h3 className="mt-3 text-sm font-semibold text-[#17233d]">Upload a dataset to begin</h3><p className="mt-1 text-xs text-slate-500">KPIs and trends will be calculated by the CompanyIQ analysis service.</p></Card>}
    {!loading && analysis && <>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-xl border border-[#e0e6fb] bg-[#f7f8ff] px-4 py-3 text-[10px] text-slate-600"><span><strong className="font-semibold text-slate-700">Live EDA:</strong> {analysis.original_filename}</span><span>{analysis.scope.analyzed_rows.toLocaleString()} analyzed rows</span><span>Category: {analysis.classification.likely_category} ({(analysis.classification.category_confidence * 100).toFixed(0)}% confidence)</span></div>
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">{[["Analyzed rows", analysis.scope.analyzed_rows.toLocaleString(), "of " + analysis.scope.total_rows.toLocaleString()], ["Measures", analysis.classification.measure_columns.length, analysis.classification.measure_columns.join(", ") || "None detected"], ["Dimensions", analysis.classification.dimension_columns.length, analysis.classification.dimension_columns.join(", ") || "None detected"], ["Calculated KPIs", analysis.kpis.length, `${analysis.unavailable_kpis.length} unavailable safely`]].map(([label, value, detail]) => <Card key={String(label)} className="border-slate-200/80 p-4"><p className="text-[10px] font-medium text-slate-500">{label}</p><p className="mt-2 text-[23px] font-semibold tabular-nums text-[#17233d]">{value}</p><p className="mt-1 line-clamp-2 text-[9px] text-slate-400">{detail}</p></Card>)}</section>
      <section><div className="mb-3 flex items-end justify-between"><div><h3 className="text-sm font-semibold text-[#17233d]">Verified KPIs</h3><p className="mt-1 text-[10px] text-slate-400">Every value includes its formula and source columns.</p></div></div><div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">{analysis.kpis.map((kpi) => <Card key={kpi.name} className="border-slate-200/80 p-4"><div className="flex items-start justify-between gap-3"><div><p className="text-[10px] font-medium text-slate-500">{kpi.name}</p><p className="mt-2 text-xl font-semibold tabular-nums text-[#17233d]">{kpi.value.toLocaleString()} {kpi.unit ?? ""}</p></div><TrendingUp className="size-4 text-[#526de5]" /></div><p className="mt-2 text-[10px] leading-4 text-slate-500">{kpi.explanation}</p><p className="mt-2 text-[9px] text-slate-400">Source: {kpi.source_columns.join(", ")}</p></Card>)}</div></section>
      {analysis.time_trends.length > 0 && <section><h3 className="text-sm font-semibold text-[#17233d]">Observed time trends</h3><div className="mt-3 grid grid-cols-1 gap-3 xl:grid-cols-2">{analysis.time_trends.map((trend) => <Card key={`${trend.time_column}-${trend.metric_column}`} className="border-slate-200/80 p-4"><div className="flex items-start justify-between gap-3"><div><h4 className="text-xs font-semibold text-[#17233d]">{trend.metric_column} by {trend.time_column}</h4><p className="mt-1 text-[9px] text-slate-400">{trend.aggregation} · {trend.frequency}{trend.latest_change_percent == null ? "" : ` · latest change ${trend.latest_change_percent.toFixed(1)}%`}</p></div></div><div className="mt-4 flex h-36 items-end gap-1 border-b border-l border-slate-200 px-2 pb-1">{trend.points.slice(-24).map((point) => <div key={`${point.period}-${point.value}`} title={`${point.period}: ${point.value.toLocaleString()}`} className="min-w-1 flex-1 rounded-t bg-[#526de5] hover:bg-[#425bd1]" style={{ height: `${Math.max(4, (point.value / maxTrend) * 100)}%` }} />)}</div><div className="mt-2 flex justify-between text-[8px] text-slate-400"><span>{trend.points[0]?.period}</span><span>{trend.points.at(-1)?.period}</span></div></Card>)}</div></section>}
      <section><div className="mb-3"><h3 className="text-sm font-semibold text-[#17233d]">Recommended visual analysis</h3><p className="mt-1 text-[10px] text-slate-400">Charts are generated from the selected dataset’s detected dimensions, measures, dates, and correlations.</p></div><LiveChartGrid charts={charts} /></section>
      <section className="grid grid-cols-1 gap-3 xl:grid-cols-2"><Card className="border-slate-200/80"><div className="border-b border-slate-100 px-5 py-4"><h3 className="text-sm font-semibold text-[#17233d]">Business findings</h3><p className="mt-1 text-[10px] text-slate-400">Evidence-backed patterns from the selected dataset.</p></div><div className="divide-y divide-slate-100">{insights?.findings?.length ? insights.findings.map((finding) => <div key={finding.title} className="px-5 py-4"><div className="flex flex-wrap gap-2"><span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-1 text-[9px] font-medium text-slate-600">{finding.category}</span><span className="text-[10px] text-slate-400">{finding.severity}</span></div><h4 className="mt-2 text-[11px] font-semibold text-slate-700">{finding.title}</h4><p className="mt-1 text-[10px] leading-4 text-slate-500">{finding.explanation}</p></div>) : <p className="px-5 py-10 text-center text-xs text-slate-400">No business findings were returned for this dataset.</p>}</div></Card><Card className="border-slate-200/80"><div className="border-b border-slate-100 px-5 py-4"><h3 className="text-sm font-semibold text-[#17233d]">Analysis notes and limits</h3></div><div className="space-y-3 px-5 py-4 text-[10px] leading-4 text-slate-500">{[...analysis.analysis_notes, ...analysis.unavailable_kpis.map((item) => `${item.name}: ${item.reason}`)].map((note, index) => <p key={`${note}-${index}`} className="border-b border-slate-100 pb-3">{note}</p>)}</div></Card></section>
    </>}
    {selected && analysis && <p className="px-1 text-[9px] text-slate-400">Calculated {new Date(analysis.analyzed_at).toLocaleString()} · no metrics were substituted from sample data.</p>}
  </div>;
}

function csv(value: string | number) { return `"${String(value).replaceAll('"', '""')}"`; }
