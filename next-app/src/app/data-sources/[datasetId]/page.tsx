"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowLeft, CheckCircle2, Clock3, Columns3, Database, FileSpreadsheet, FileText, Rows3, Table2 } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { companyIqFetch, type DatasetPreviewResponse } from "@/lib/ai-analyst";
import { formatFileSize, formatUploadedDate } from "@/lib/dataset-data";

interface DatasetPreviewRouteProps {
  params: Promise<{ datasetId: string }>;
}

export default function DatasetPreviewRoute({ params }: DatasetPreviewRouteProps) {
  const [datasetId, setDatasetId] = useState<string | null>(null);
  const [preview, setPreview] = useState<DatasetPreviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    params.then(({ datasetId: resolvedId }) => {
      if (!active) return;
      setDatasetId(resolvedId);
      companyIqFetch<DatasetPreviewResponse>(`datasets/${resolvedId}/preview?limit=10`)
        .then((response) => { if (active) setPreview(response); })
        .catch((cause) => { if (active) setError(cause instanceof Error ? cause.message : "Unable to load this dataset preview."); });
    });
    return () => { active = false; };
  }, [params]);

  if (error) {
    return <AppShell><StateCard title="Dataset preview unavailable" message={error} action={<Button asChild variant="outline" size="sm"><Link href="/data-sources">Back to Data Sources</Link></Button>} /></AppShell>;
  }
  if (!preview || !datasetId) {
    return <AppShell><StateCard title="Loading dataset preview" message="CompanyIQ is retrieving the uploaded file schema and rows." /></AppShell>;
  }

  const dataset = preview.metadata;
  const FileIcon = dataset.file_format === "csv" ? FileText : FileSpreadsheet;
  const columns = preview.column_names.map((name) => ({ name, dataType: preview.data_types[name] ?? "unknown" }));

  return (
    <AppShell>
      <div className="mx-auto w-full max-w-[1440px] space-y-5">
        <div>
          <Button asChild variant="ghost" size="sm" className="-ml-2 mb-3 h-8 px-2 text-[11px] text-slate-500 hover:text-[#435dcc]"><Link href="/data-sources"><ArrowLeft aria-hidden="true" className="size-3.5" />Back to Data Sources</Link></Button>
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div className="flex min-w-0 items-start gap-3">
              <span className="mt-1 grid size-10 shrink-0 place-items-center rounded-xl border border-slate-200 bg-white text-slate-500 shadow-sm"><FileIcon aria-hidden="true" className="size-5" /></span>
              <div className="min-w-0"><div className="mb-1 flex items-center gap-2 text-[10px] font-semibold tracking-[0.12em] text-slate-400 uppercase">Dataset preview <span className="rounded-full border border-emerald-100 bg-emerald-50 px-2 py-0.5 text-[9px] font-medium tracking-normal text-emerald-700 normal-case">Live API data</span></div><h2 className="break-all text-[22px] font-semibold tracking-[-0.04em] text-[#17233d] sm:text-[26px]">{dataset.original_filename}</h2><p className="mt-1 text-[11px] text-slate-500">Schema and rows parsed from the uploaded workspace dataset.</p></div>
            </div>
            <span className="inline-flex w-fit items-center gap-1.5 rounded-full border border-emerald-100 bg-emerald-50 px-2.5 py-1.5 text-[10px] font-medium text-emerald-700"><span className="size-1.5 rounded-full bg-emerald-500" />Ready</span>
          </div>
        </div>

        <section aria-label="Dataset metadata" className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          <MetadataCard icon={<FileIcon aria-hidden="true" className="size-4" />} label="File format" value={dataset.file_format.toUpperCase()} detail="Uploaded source" />
          <MetadataCard icon={<Database aria-hidden="true" className="size-4" />} label="File size" value={formatFileSize(dataset.file_size)} detail="Stored by CompanyIQ" />
          <MetadataCard icon={<Clock3 aria-hidden="true" className="size-4" />} label="Uploaded" value={formatUploadedDate(dataset.uploaded_at)} detail="Workspace activity" />
          <MetadataCard icon={<CheckCircle2 aria-hidden="true" className="size-4" />} label="Total rows" value={dataset.total_rows.toLocaleString("en-US")} detail={`${dataset.total_columns} columns in source`} />
        </section>

        <Card className="overflow-hidden border-slate-200/80 shadow-[0_3px_14px_rgba(24,39,75,0.035)]"><div className="flex flex-col justify-between gap-1 border-b border-slate-100 px-4 py-4 sm:flex-row sm:items-center sm:px-5"><div><h3 className="text-sm font-semibold text-[#17233d]">Column schema</h3><p className="mt-1 text-[10px] text-slate-500">Fields and inferred types from the uploaded file</p></div><span className="inline-flex items-center gap-1.5 text-[10px] text-slate-500"><Columns3 aria-hidden="true" className="size-3.5" />{columns.length} total columns</span></div><div className="grid grid-cols-1 gap-2 p-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 sm:p-5">{columns.map((column, index) => <div key={column.name} className="flex min-w-0 items-center justify-between gap-3 rounded-lg border border-slate-100 bg-slate-50/60 px-3 py-2.5"><div className="flex min-w-0 items-center gap-2.5"><span className="grid size-6 shrink-0 place-items-center rounded-md bg-white text-[9px] font-semibold text-slate-400 ring-1 ring-slate-200/80">{String(index + 1).padStart(2, "0")}</span><span className="truncate text-[11px] font-medium text-slate-700">{column.name}</span></div><span className="shrink-0 rounded-md border border-slate-200/80 bg-white px-2 py-1 text-[9px] text-slate-500">{column.dataType}</span></div>)}</div></Card>

        <Card className="overflow-hidden border-slate-200/80 shadow-[0_3px_14px_rgba(24,39,75,0.035)]"><div className="flex flex-col justify-between gap-2 border-b border-slate-100 px-4 py-4 sm:flex-row sm:items-center sm:px-5"><div><h3 className="text-sm font-semibold text-[#17233d]">Uploaded rows</h3><p className="mt-1 text-[10px] text-slate-500">The first {preview.returned_rows} rows returned by the CompanyIQ API</p></div><div className="flex items-center gap-3 text-[10px] text-slate-500"><span className="inline-flex items-center gap-1.5"><Rows3 aria-hidden="true" className="size-3.5" />{dataset.total_rows.toLocaleString("en-US")} total rows</span><span className="inline-flex items-center gap-1.5"><Columns3 aria-hidden="true" className="size-3.5" />{dataset.total_columns} columns</span></div></div><div className="overflow-x-auto"><table className="w-full min-w-[900px] border-collapse text-left"><thead><tr className="border-b border-slate-100 bg-slate-50/70">{columns.map((column) => <th key={column.name} scope="col" className="whitespace-nowrap px-4 py-3 text-[10px] font-semibold text-slate-500">{column.name}<span className="mt-1 block text-[9px] font-normal text-slate-400">{column.dataType}</span></th>)}</tr></thead><tbody className="divide-y divide-slate-100">{preview.rows.map((row, rowIndex) => <tr key={String(row[columns[0]?.name] ?? rowIndex)} className="transition-colors hover:bg-[#fafbff]">{columns.map((column) => <td key={column.name} className="whitespace-nowrap px-4 py-3 text-[11px] text-slate-600">{formatCell(row[column.name])}</td>)}</tr>)}</tbody></table></div><div className="flex items-start gap-2 border-t border-slate-100 bg-slate-50/50 px-4 py-3 text-[10px] leading-4 text-slate-500 sm:px-5"><Table2 aria-hidden="true" className="mt-0.5 size-3.5 shrink-0 text-slate-400" /><span>Rows are read from the uploaded dataset. Values shown here are a bounded preview; analytics use the complete stored file.</span></div></Card>
      </div>
    </AppShell>
  );
}

function formatCell(value: unknown): string { if (value === null || value === undefined) return "—"; if (typeof value === "number") return value.toLocaleString("en-US"); if (typeof value === "object") return JSON.stringify(value); return String(value); }
function StateCard({ title, message, action }: { title: string; message: string; action?: React.ReactNode }) { return <div className="mx-auto flex min-h-[55vh] w-full max-w-[640px] items-center justify-center px-5"><Card className="w-full border-slate-200/80 p-8 text-center"><h2 className="text-base font-semibold text-[#17233d]">{title}</h2><p className="mt-2 text-xs leading-5 text-slate-500">{message}</p>{action && <div className="mt-5">{action}</div>}</Card></div>; }
function MetadataCard({ icon, label, value, detail }: { icon: React.ReactNode; label: string; value: string; detail: string }) { return <Card className="border-slate-200/80 p-4 shadow-[0_2px_10px_rgba(24,39,75,0.03)] sm:p-4"><div className="flex items-start justify-between gap-3"><div><p className="text-[10px] font-medium text-slate-500">{label}</p><p className="mt-2 text-[17px] font-semibold tracking-[-0.03em] text-[#17233d]">{value}</p><p className="mt-1 text-[9px] text-slate-400">{detail}</p></div><span className="grid size-8 place-items-center rounded-lg bg-[#f1f3ff] text-[#526de5]">{icon}</span></div></Card>; }
