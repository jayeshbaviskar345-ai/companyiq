import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft, CheckCircle2, Clock3, Columns3, Database, FileSpreadsheet, FileText, Rows3, Table2 } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { datasetPreviews, formatFileSize, formatUploadedDate, getStatusLabel, sampleDatasets } from "@/lib/dataset-data";

const statusStyles = {
  ready: "border-emerald-100 bg-emerald-50 text-emerald-700",
  processing: "border-sky-100 bg-sky-50 text-sky-700",
  "needs-review": "border-amber-100 bg-amber-50 text-amber-700",
};

export default async function DatasetPreviewRoute({ params }: { params: Promise<{ datasetId: string }> }) {
  const { datasetId } = await params;
  const dataset = sampleDatasets.find((item) => item.id === datasetId);
  const preview = datasetPreviews[datasetId];
  if (!dataset || !preview) notFound();

  const FileIcon = dataset.format === "CSV" ? FileText : FileSpreadsheet;

  return (
    <AppShell>
      <div className="mx-auto w-full max-w-[1440px] space-y-5">
        <div>
          <Button asChild variant="ghost" size="sm" className="-ml-2 mb-3 h-8 px-2 text-[11px] text-slate-500 hover:text-[#435dcc]">
            <Link href="/data-sources"><ArrowLeft aria-hidden="true" className="size-3.5" />Back to Data Sources</Link>
          </Button>
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div className="flex min-w-0 items-start gap-3">
              <span className="mt-1 grid size-10 shrink-0 place-items-center rounded-xl border border-slate-200 bg-white text-slate-500 shadow-sm"><FileIcon aria-hidden="true" className="size-5" /></span>
              <div className="min-w-0">
                <div className="mb-1 flex items-center gap-2 text-[10px] font-semibold tracking-[0.12em] text-slate-400 uppercase">Dataset preview <span className="rounded-full border border-violet-100 bg-violet-50 px-2 py-0.5 text-[9px] font-medium tracking-normal text-violet-700 normal-case">Mock data</span></div>
                <h2 className="break-all text-[22px] font-semibold tracking-[-0.04em] text-[#17233d] sm:text-[26px]">{dataset.name}</h2>
                <p className="mt-1 text-[11px] text-slate-500">Preview schema and example rows for this workspace dataset.</p>
              </div>
            </div>
            <span className={`inline-flex w-fit items-center gap-1.5 rounded-full border px-2.5 py-1.5 text-[10px] font-medium ${statusStyles[dataset.status]}`}><span className={`size-1.5 rounded-full ${dataset.status === "ready" ? "bg-emerald-500" : dataset.status === "processing" ? "bg-sky-500" : "bg-amber-500"}`} />{getStatusLabel(dataset.status)}</span>
          </div>
        </div>

        <section aria-label="Dataset metadata" className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          <MetadataCard icon={<FileIcon aria-hidden="true" className="size-4" />} label="File format" value={dataset.format} detail="Spreadsheet source" />
          <MetadataCard icon={<Database aria-hidden="true" className="size-4" />} label="File size" value={formatFileSize(dataset.sizeBytes)} detail="Mock dataset metadata" />
          <MetadataCard icon={<Clock3 aria-hidden="true" className="size-4" />} label="Uploaded" value={formatUploadedDate(dataset.uploadedAt)} detail="Sample activity" />
          <MetadataCard icon={<CheckCircle2 aria-hidden="true" className="size-4" />} label="Total rows" value={dataset.rows.toLocaleString("en-US")} detail={`${dataset.columns} columns in source`} />
        </section>

        <Card className="overflow-hidden border-slate-200/80 shadow-[0_3px_14px_rgba(24,39,75,0.035)]">
          <div className="flex flex-col justify-between gap-1 border-b border-slate-100 px-4 py-4 sm:flex-row sm:items-center sm:px-5">
            <div><h3 className="text-sm font-semibold text-[#17233d]">Column schema</h3><p className="mt-1 text-[10px] text-slate-500">Field names and inferred sample types</p></div>
            <span className="inline-flex items-center gap-1.5 text-[10px] text-slate-500"><Columns3 aria-hidden="true" className="size-3.5" />{dataset.columns} total columns</span>
          </div>
          <div className="grid grid-cols-1 gap-2 p-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 sm:p-5">
            {preview.columns.map((column, index) => (
              <div key={column.name} className="flex min-w-0 items-center justify-between gap-3 rounded-lg border border-slate-100 bg-slate-50/60 px-3 py-2.5">
                <div className="flex min-w-0 items-center gap-2.5"><span className="grid size-6 shrink-0 place-items-center rounded-md bg-white text-[9px] font-semibold text-slate-400 ring-1 ring-slate-200/80">{String(index + 1).padStart(2, "0")}</span><span className="truncate text-[11px] font-medium text-slate-700">{column.name}</span></div>
                <span className="shrink-0 rounded-md border border-slate-200/80 bg-white px-2 py-1 text-[9px] text-slate-500">{column.dataType}</span>
              </div>
            ))}
          </div>
        </Card>

        <Card className="overflow-hidden border-slate-200/80 shadow-[0_3px_14px_rgba(24,39,75,0.035)]">
          <div className="flex flex-col justify-between gap-2 border-b border-slate-100 px-4 py-4 sm:flex-row sm:items-center sm:px-5">
            <div><h3 className="text-sm font-semibold text-[#17233d]">Sample rows</h3><p className="mt-1 text-[10px] text-slate-500">A small mock preview of the dataset structure</p></div>
            <div className="flex items-center gap-3 text-[10px] text-slate-500"><span className="inline-flex items-center gap-1.5"><Rows3 aria-hidden="true" className="size-3.5" />{dataset.rows.toLocaleString("en-US")} total rows</span><span className="inline-flex items-center gap-1.5"><Columns3 aria-hidden="true" className="size-3.5" />{dataset.columns} columns</span></div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] border-collapse text-left">
              <thead><tr className="border-b border-slate-100 bg-slate-50/70">{preview.columns.map((column) => <th key={column.name} scope="col" className="whitespace-nowrap px-4 py-3 text-[10px] font-semibold text-slate-500">{column.name}<span className="mt-1 block text-[9px] font-normal text-slate-400">{column.dataType}</span></th>)}</tr></thead>
              <tbody className="divide-y divide-slate-100">{preview.sampleRows.map((row, rowIndex) => <tr key={String(row[preview.primaryKey] ?? rowIndex)} className="transition-colors hover:bg-[#fafbff]">{preview.columns.map((column) => <td key={column.name} className="whitespace-nowrap px-4 py-3 text-[11px] text-slate-600">{typeof row[column.name] === "number" ? row[column.name].toLocaleString("en-US") : row[column.name]}</td>)}</tr>)}</tbody>
            </table>
          </div>
          <div className="flex items-start gap-2 border-t border-slate-100 bg-slate-50/50 px-4 py-3 text-[10px] leading-4 text-slate-500 sm:px-5"><Table2 aria-hidden="true" className="mt-0.5 size-3.5 shrink-0 text-slate-400" /><span>Showing {preview.sampleRows.length} example rows from mock preview data. No source file is connected or parsed in this frontend-only demo.</span></div>
        </Card>
      </div>
    </AppShell>
  );
}

function MetadataCard({ icon, label, value, detail }: { icon: React.ReactNode; label: string; value: string; detail: string }) {
  return <Card className="border-slate-200/80 p-4 shadow-[0_2px_10px_rgba(24,39,75,0.03)] sm:p-4">
    <div className="flex items-start justify-between gap-3"><div><p className="text-[10px] font-medium text-slate-500">{label}</p><p className="mt-2 text-[17px] font-semibold tracking-[-0.03em] text-[#17233d]">{value}</p><p className="mt-1 text-[9px] text-slate-400">{detail}</p></div><span className="grid size-8 place-items-center rounded-lg bg-[#f1f3ff] text-[#526de5]">{icon}</span></div>
  </Card>;
}
