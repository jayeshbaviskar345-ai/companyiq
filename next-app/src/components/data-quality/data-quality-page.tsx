"use client";

import { useEffect, useState } from "react";
import { Activity, AlertTriangle, CheckCircle2, Database, Gauge, LoaderCircle, RefreshCw, ShieldCheck, TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { companyIqFetch, type DatasetListResponse, type DatasetMetadata } from "@/lib/ai-analyst";

type QualityResponse = {
  original_filename: string;
  quality_score: number;
  quality_level: string;
  evaluated_at: string;
  statistics: {
    total_rows: number;
    total_columns: number;
    total_cells: number;
    missing_values: number;
    duplicate_rows: number;
    invalid_values: number;
    inconsistent_values: number;
    potential_outlier_values: number;
  };
  issues: Array<{ code: string; dimension: string; severity: string; message: string; recommendation: string; columns: string[]; affected_count: number; affected_percentage: number | null }>;
  affected_columns: string[];
  accuracy_disclaimer: string;
};

export function DataQualityPage() {
  const [datasets, setDatasets] = useState<DatasetMetadata[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [quality, setQuality] = useState<QualityResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function loadQuality(id: string) {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const result = await companyIqFetch<QualityResponse>(`datasets/${id}/quality`);
      setQuality(result);
    } catch (cause) {
      setQuality(null);
      setError(cause instanceof Error ? cause.message : "Quality analysis could not be loaded.");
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
        if (first) void loadQuality(first);
        else setLoading(false);
      })
      .catch((cause) => {
        setError(cause instanceof Error ? cause.message : "Datasets could not be loaded.");
        setLoading(false);
      });
  }, []);

  const selected = datasets.find((item) => item.dataset_id === datasetId);
  const statistics = quality?.statistics;
  const metricCards = statistics ? [
    ["Quality score", `${quality.quality_score.toFixed(1)}/100`, quality.quality_level, Gauge, "blue"],
    ["Missing values", statistics.missing_values.toLocaleString(), `${statistics.total_cells ? ((statistics.missing_values / statistics.total_cells) * 100).toFixed(2) : "0.00"}% of cells`, AlertTriangle, "amber"],
    ["Duplicate rows", statistics.duplicate_rows.toLocaleString(), `${statistics.total_rows.toLocaleString()} total rows`, ShieldCheck, "violet"],
    ["Potential outliers", statistics.potential_outlier_values.toLocaleString(), "numeric values flagged", Activity, "rose"],
  ] : [];

  return <div className="mx-auto w-full max-w-[1440px] space-y-5">
    <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div><div className="mb-2 flex items-center gap-2 text-[10px] font-semibold tracking-[0.13em] text-slate-400 uppercase"><ShieldCheck className="size-3.5 text-[#526de5]" />Data governance</div><h2 className="text-[25px] font-semibold tracking-[-0.045em] text-[#17233d] sm:text-[28px]">Data Quality</h2><p className="mt-1.5 text-[12px] text-slate-500">Quality scores and findings calculated from the selected uploaded dataset.</p></div>
      <div className="flex flex-wrap items-end gap-2"><label className="block min-w-[230px]"><span className="mb-1 block text-[9px] font-semibold tracking-[0.08em] text-slate-400 uppercase">Dataset</span><select aria-label="Select a dataset" value={datasetId} onChange={(event) => { const id = event.target.value; setDatasetId(id); void loadQuality(id); }} disabled={datasets.length === 0 || loading} className="h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-[11px] text-slate-700 outline-none focus:border-[#a5b0ee]">{datasets.length === 0 ? <option value="">No uploaded datasets</option> : datasets.map((dataset) => <option key={dataset.dataset_id} value={dataset.dataset_id}>{dataset.original_filename}</option>)}</select></label><Button type="button" onClick={() => void loadQuality(datasetId)} disabled={!datasetId || loading} className="h-10 bg-[#526de5] text-[10px] hover:bg-[#425bd1]"><RefreshCw className="size-3.5" />Refresh</Button></div>
    </section>

    {error && <div role="alert" className="flex items-start gap-2 rounded-xl border border-rose-100 bg-rose-50 px-3.5 py-3 text-[11px] text-rose-700"><TriangleAlert className="mt-0.5 size-3.5 shrink-0" />{error}</div>}
    {loading && <div className="flex items-center justify-center gap-2 py-20 text-xs text-slate-400"><LoaderCircle className="size-4 animate-spin text-[#526de5]" />Analyzing uploaded data…</div>}
    {!loading && !error && !quality && <Card className="px-6 py-16 text-center"><Database className="mx-auto size-7 text-slate-300" /><h3 className="mt-3 text-sm font-semibold text-[#17233d]">Upload a dataset to begin</h3><p className="mt-1 text-xs text-slate-500">Quality analysis will appear here after the FastAPI upload succeeds.</p></Card>}
    {!loading && quality && statistics && <>
      <div className="flex items-center gap-2 rounded-xl border border-[#e0e6fb] bg-[#f7f8ff] px-4 py-3 text-[10px] text-slate-600"><CheckCircle2 className="size-4 text-emerald-600" /><span><strong className="font-semibold text-slate-700">Live analysis.</strong> {quality.original_filename} was evaluated from {statistics.total_rows.toLocaleString()} rows and {statistics.total_columns} columns.</span></div>
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">{metricCards.map(([label, value, detail, Icon, accent]) => <MetricCard key={String(label)} label={String(label)} value={String(value)} detail={String(detail)} icon={Icon as typeof Gauge} accent={String(accent)} />)}</section>
      <div className="grid grid-cols-1 gap-3 xl:grid-cols-[1.2fr_0.8fr]">
        <Card className="overflow-hidden border-slate-200/80"><div className="border-b border-slate-100 px-5 py-4"><h3 className="text-sm font-semibold text-[#17233d]">Detected quality issues</h3><p className="mt-1 text-[10px] text-slate-500">Findings returned by the deterministic quality service.</p></div><div className="divide-y divide-slate-100">{quality.issues.length === 0 ? <p className="px-5 py-10 text-center text-xs text-emerald-700">No quality issues were detected.</p> : quality.issues.map((issue) => <div key={`${issue.code}-${issue.dimension}`} className="px-5 py-4"><div className="flex flex-wrap items-center gap-2"><span className="rounded-full border border-amber-100 bg-amber-50 px-2 py-1 text-[9px] font-semibold text-amber-700">{issue.severity}</span><span className="text-[11px] font-semibold text-slate-700">{issue.dimension}</span><span className="text-[10px] text-slate-400">{issue.affected_count.toLocaleString()} affected</span></div><p className="mt-2 text-[11px] leading-5 text-slate-700">{issue.message}</p><p className="mt-1 text-[10px] leading-4 text-slate-500">Recommendation: {issue.recommendation}</p>{issue.columns.length > 0 && <p className="mt-2 text-[9px] text-slate-400">Columns: {issue.columns.join(", ")}</p>}</div>)}</div></Card>
        <Card className="border-slate-200/80"><div className="border-b border-slate-100 px-5 py-4"><h3 className="text-sm font-semibold text-[#17233d]">Analysis scope</h3><p className="mt-1 text-[10px] text-slate-500">Transparent counts used in the quality score.</p></div><div className="space-y-3 px-5 py-4 text-[11px]">{[["Rows", statistics.total_rows], ["Columns", statistics.total_columns], ["Cells", statistics.total_cells], ["Invalid values", statistics.invalid_values], ["Inconsistent values", statistics.inconsistent_values]].map(([label, value]) => <div key={String(label)} className="flex justify-between border-b border-slate-100 pb-2"><span className="text-slate-500">{label}</span><span className="font-semibold tabular-nums text-slate-700">{Number(value).toLocaleString()}</span></div>)}<div className="pt-2 text-[10px] leading-4 text-slate-500">{quality.accuracy_disclaimer}</div></div></Card>
      </div>
    </>}
    {selected && quality && <p className="px-1 text-[9px] text-slate-400">Evaluated {new Date(quality.evaluated_at).toLocaleString()} · source file: {selected.original_filename}</p>}
  </div>;
}

function MetricCard({ label, value, detail, icon: Icon, accent }: { label: string; value: string; detail: string; icon: typeof Gauge; accent: string }) {
  const styles: Record<string, string> = { blue: "bg-[#eef1ff] text-[#526de5]", amber: "bg-amber-50 text-amber-600", violet: "bg-violet-50 text-violet-600", rose: "bg-rose-50 text-rose-600" };
  return <Card className="border-slate-200/80 p-4 shadow-[0_2px_9px_rgba(24,39,75,0.03)]"><div className="flex items-start justify-between gap-3"><div><p className="text-[10px] font-medium text-slate-500">{label}</p><p className="mt-2 text-[23px] font-semibold tabular-nums tracking-[-0.045em] text-[#17233d]">{value}</p><p className="mt-1 text-[9px] text-slate-400">{detail}</p></div><span className={`grid size-9 place-items-center rounded-xl ${styles[accent] ?? styles.blue}`}><Icon className="size-4" /></span></div></Card>;
}
