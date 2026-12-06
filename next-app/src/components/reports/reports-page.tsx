"use client";

import { useEffect, useState } from "react";
import { CalendarDays, Download, FileBarChart2, LoaderCircle, Plus, RefreshCw, Trash2, TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { companyIqFetch, type DatasetMetadata } from "@/lib/ai-analyst";
import { formatFileSize, loadDatasets, loadReports, reportDownloadUrl, type ReportMetadata } from "@/lib/reports";

export function ReportsPage() {
  const [datasets, setDatasets] = useState<DatasetMetadata[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [reports, setReports] = useState<ReportMetadata[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const selectedDataset = datasets.find((item) => item.dataset_id === datasetId) ?? null;

  async function refreshDatasets() {
    setLoading(true);
    setError(null);
    try {
      const result = await loadDatasets();
      setDatasets(result.items);
      setDatasetId((current) => current && result.items.some((item) => item.dataset_id === current) ? current : result.items[0]?.dataset_id ?? "");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Datasets could not be loaded.");
    } finally {
      setLoading(false);
    }
  }

  async function refreshReports(id: string) {
    if (!id) { setReports([]); return; }
    try {
      const result = await loadReports(id);
      setReports(result.items);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Report history could not be loaded.");
    }
  }

  useEffect(() => { void refreshDatasets(); }, []);
  useEffect(() => { void refreshReports(datasetId); }, [datasetId]);

  async function generateReport() {
    if (!datasetId || generating) return;
    setGenerating(true);
    setError(null);
    try {
      const created = await companyIqFetch<ReportMetadata>(`datasets/${datasetId}/reports`, { method: "POST", body: JSON.stringify({}) });
      setReports((current) => [created, ...current]);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The executive report could not be generated.");
    } finally {
      setGenerating(false);
    }
  }

  async function deleteReport(report: ReportMetadata) {
    if (!window.confirm("Delete this generated PDF report?")) return;
    setDeleting(report.report_id);
    setError(null);
    try {
      await companyIqFetch<void>(`datasets/${datasetId}/reports/${report.report_id}`, { method: "DELETE" });
      setReports((current) => current.filter((item) => item.report_id !== report.report_id));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The report could not be deleted.");
    } finally {
      setDeleting(null);
    }
  }

  return (
    <div className="mx-auto w-full max-w-[1440px] space-y-5">
      <section className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
        <div>
          <div className="mb-2 flex items-center gap-2 text-[10px] font-semibold tracking-[0.13em] text-slate-400 uppercase"><FileBarChart2 className="size-3.5 text-[#8972e8]" />Executive reporting</div>
          <h2 className="text-[25px] font-semibold tracking-[-0.045em] text-[#17233d] sm:text-[28px]">Reports</h2>
          <p className="mt-1.5 max-w-xl text-[12px] leading-5 text-slate-500">Generate polished PDF reports from your dataset’s verified KPIs, quality findings, trends, charts, and AI recommendations.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select aria-label="Select report dataset" value={datasetId} onChange={(event) => setDatasetId(event.target.value)} disabled={loading || datasets.length === 0 || generating} className="h-9 min-w-[220px] max-w-[min(88vw,360px)] rounded-lg border border-slate-200 bg-white px-3 text-[11px] text-slate-700 outline-none focus:border-[#a5b0ee] focus:ring-2 focus:ring-[#eef1ff]"><option value="">{loading ? "Loading datasets…" : "Select a dataset"}</option>{datasets.map((dataset) => <option key={dataset.dataset_id} value={dataset.dataset_id}>{dataset.original_filename}</option>)}</select>
          <Button type="button" onClick={() => void generateReport()} disabled={!selectedDataset || generating} className="h-9 bg-[#526de5] px-3 text-[11px] shadow-[0_2px_5px_rgba(82,109,229,0.16)] hover:bg-[#425bd1]">{generating ? <LoaderCircle className="size-3.5 animate-spin" /> : <Plus className="size-3.5" />}{generating ? "Generating PDF…" : "Generate report"}</Button>
        </div>
      </section>

      {error && <div role="alert" className="flex flex-col gap-2 rounded-xl border border-rose-100 bg-rose-50/70 px-3.5 py-3 sm:flex-row sm:items-center sm:justify-between"><p className="flex items-start gap-2 text-[11px] leading-5 text-rose-700"><TriangleAlert className="mt-0.5 size-3.5 shrink-0" />{error}</p><Button type="button" variant="outline" onClick={() => { setError(null); void refreshDatasets(); }} className="h-7 border-rose-200 bg-white px-2.5 text-[10px] text-rose-700"><RefreshCw className="size-3" />Retry</Button></div>}

      {!loading && datasets.length === 0 && <Card className="border-slate-200/80 bg-white shadow-[0_3px_14px_rgba(24,39,75,0.035)]"><CardContent className="mx-auto max-w-xl px-5 py-16 text-center"><div className="mx-auto grid size-12 place-items-center rounded-2xl bg-[#eef1ff] text-[#526de5]"><FileBarChart2 className="size-5" /></div><h3 className="mt-4 text-sm font-semibold text-[#17233d]">No backend datasets yet</h3><p className="mt-2 text-xs leading-5 text-slate-500">Upload a CSV or Excel dataset through the CompanyIQ API before generating an executive report.</p><code className="mt-4 inline-block rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-[10px] text-slate-600">POST /api/v1/datasets/upload</code></CardContent></Card>}

      {selectedDataset && <section className="space-y-3"><Card className="border-slate-200/80 bg-white shadow-[0_3px_14px_rgba(24,39,75,0.035)]"><CardContent className="flex flex-col justify-between gap-3 px-4 py-4 sm:flex-row sm:items-center sm:px-5"><div className="flex items-center gap-3"><div className="grid size-9 place-items-center rounded-xl bg-[#eef1ff] text-[#526de5]"><FileBarChart2 className="size-[18px]" /></div><div><h3 className="text-xs font-semibold text-[#17233d]">{selectedDataset.original_filename}</h3><p className="mt-0.5 text-[10px] text-slate-400">{selectedDataset.total_rows.toLocaleString()} rows · {selectedDataset.total_columns} columns · reports are generated server-side</p></div></div><span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-100 bg-emerald-50 px-2.5 py-1 text-[9px] font-medium text-emerald-700"><span className="size-1.5 rounded-full bg-emerald-500" />Evidence-grounded PDF</span></CardContent></Card>

        <Card className="border-slate-200/80 bg-white shadow-[0_3px_14px_rgba(24,39,75,0.035)]"><div className="flex items-center justify-between border-b border-slate-100 px-4 py-3.5 sm:px-5"><div><h3 className="text-xs font-semibold text-[#17233d]">Report history</h3><p className="mt-0.5 text-[10px] text-slate-400">Generated reports for this dataset</p></div><span className="rounded-full bg-slate-50 px-2 py-1 text-[10px] font-medium text-slate-500">{reports.length} {reports.length === 1 ? "report" : "reports"}</span></div><div className="divide-y divide-slate-100">{reports.length === 0 ? <div className="px-5 py-14 text-center"><div className="mx-auto grid size-11 place-items-center rounded-2xl bg-slate-50 text-slate-400"><FileBarChart2 className="size-5" /></div><p className="mt-3 text-xs font-medium text-slate-600">No reports generated yet</p><p className="mt-1 text-[10px] text-slate-400">Generate a report to create a management-ready PDF.</p></div> : reports.map((report) => <div key={report.report_id} className="flex flex-col gap-3 px-4 py-4 transition hover:bg-slate-50/60 sm:flex-row sm:items-center sm:justify-between sm:px-5"><div className="flex min-w-0 items-center gap-3"><div className="grid size-9 shrink-0 place-items-center rounded-xl bg-[#f7f3ff] text-[#8972e8]"><FileBarChart2 className="size-4" /></div><div className="min-w-0"><p className="truncate text-xs font-medium text-slate-700">{report.original_filename.replace(/\.[^.]+$/, "")} Executive Report</p><p className="mt-1 flex flex-wrap items-center gap-1.5 text-[10px] text-slate-400"><CalendarDays className="size-3" />{new Date(report.generated_at).toLocaleString()}<span>·</span>{formatFileSize(report.file_size)}</p></div></div><div className="flex shrink-0 items-center gap-2"><a href={reportDownloadUrl(datasetId, report.report_id)} download className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 text-[10px] font-medium text-slate-600 transition hover:border-[#c7cff7] hover:bg-[#f7f8ff] hover:text-[#425bd1]"><Download className="size-3.5" />Download PDF</a><button type="button" onClick={() => void deleteReport(report)} disabled={deleting === report.report_id} className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-transparent px-2.5 text-[10px] text-slate-400 transition hover:border-rose-100 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50">{deleting === report.report_id ? <LoaderCircle className="size-3.5 animate-spin" /> : <Trash2 className="size-3.5" />}Delete</button></div></div>)}</div></Card>
      </section>}
    </div>
  );
}
