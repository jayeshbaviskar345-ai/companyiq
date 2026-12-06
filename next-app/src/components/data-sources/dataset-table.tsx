"use client";

import { useState } from "react";
import Link from "next/link";
import { Eye, FileSpreadsheet, FileText, MoreHorizontal, Trash2 } from "lucide-react";
import { type DatasetRecord, formatFileSize, formatUploadedDate, getStatusLabel } from "@/lib/dataset-data";

interface DatasetTableProps {
  datasets: DatasetRecord[];
  totalCount: number;
  onDelete: (datasetId: string) => void;
}

const statusStyles = {
  ready: "border-emerald-100 bg-emerald-50 text-emerald-700",
  processing: "border-sky-100 bg-sky-50 text-sky-700",
  "needs-review": "border-amber-100 bg-amber-50 text-amber-700",
};

export function DatasetTable({ datasets, totalCount, onDelete }: DatasetTableProps) {
  const [openActionsId, setOpenActionsId] = useState<string | null>(null);

  function confirmDelete(dataset: DatasetRecord) {
    const confirmed = window.confirm(`Delete ${dataset.name} from this sample dataset list? This action cannot be undone.`);
    setOpenActionsId(null);
    if (confirmed) onDelete(dataset.id);
  }

  return (
    <div>
      <div className="flex flex-col gap-1 border-b border-slate-100 px-4 py-3 sm:flex-row sm:items-center sm:justify-between sm:px-5">
        <p className="text-[11px] font-medium text-slate-700">{datasets.length === 0 ? "No datasets found" : `Showing ${datasets.length} of ${totalCount} datasets`}</p>
        <p className="text-[10px] text-slate-400">Sample workspace data · no live connection</p>
      </div>

      {datasets.length === 0 ? (
        <div className="px-5 py-14 text-center">
          <span className="mx-auto grid size-10 place-items-center rounded-xl bg-slate-100 text-slate-400"><FileSpreadsheet aria-hidden="true" className="size-5" /></span>
          <h3 className="mt-3 text-sm font-semibold text-slate-800">No matching datasets</h3>
          <p className="mt-1 text-xs text-slate-500">Try another search term or adjust your filters.</p>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[980px] border-collapse text-left">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50/70 text-[10px] font-semibold text-slate-500">
                <th scope="col" className="px-5 py-3">Dataset name</th>
                <th scope="col" className="px-3 py-3">Format</th>
                <th scope="col" className="px-3 py-3">File size</th>
                <th scope="col" className="px-3 py-3">Uploaded</th>
                <th scope="col" className="px-3 py-3 text-right">Rows</th>
                <th scope="col" className="px-3 py-3 text-right">Columns</th>
                <th scope="col" className="px-3 py-3">Status</th>
                <th scope="col" className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {datasets.map((dataset) => {
                const FileIcon = dataset.format === "CSV" ? FileText : FileSpreadsheet;
                return (
                  <tr key={dataset.id} className="group transition-colors hover:bg-[#fafbff]">
                    <td className="px-5 py-3.5">
                      <Link href={`/data-sources/${dataset.id}`} className="flex min-w-0 items-center gap-3 rounded-md outline-none focus-visible:ring-2 focus-visible:ring-[#8293ed]">
                        <span className="grid size-8 shrink-0 place-items-center rounded-lg border border-slate-100 bg-white text-slate-500 shadow-[0_1px_2px_rgba(16,24,40,0.04)]"><FileIcon aria-hidden="true" className="size-4" /></span>
                        <span className="min-w-0">
                          <span className="block truncate text-xs font-semibold text-slate-800 group-hover:text-[#435dcc]">{dataset.name}</span>
                          <span className="mt-0.5 block text-[10px] text-slate-400">Company data</span>
                        </span>
                      </Link>
                    </td>
                    <td className="px-3 py-3.5"><span className="rounded-md border border-slate-200 bg-white px-2 py-1 text-[9px] font-semibold tracking-wide text-slate-600">{dataset.format}</span></td>
                    <td className="px-3 py-3.5 text-xs text-slate-600">{formatFileSize(dataset.sizeBytes)}</td>
                    <td className="px-3 py-3.5 text-xs text-slate-600">{formatUploadedDate(dataset.uploadedAt)}</td>
                    <td className="px-3 py-3.5 text-right text-xs tabular-nums text-slate-600">{dataset.rows.toLocaleString("en-US")}</td>
                    <td className="px-3 py-3.5 text-right text-xs tabular-nums text-slate-600">{dataset.columns}</td>
                    <td className="px-3 py-3.5"><span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-1 text-[9px] font-medium ${statusStyles[dataset.status]}`}><span className={`size-1.5 rounded-full ${dataset.status === "ready" ? "bg-emerald-500" : dataset.status === "processing" ? "bg-sky-500" : "bg-amber-500"}`} />{getStatusLabel(dataset.status)}</span></td>
                    <td className="px-4 py-3.5 text-right">
                      <div className="relative inline-flex justify-end">
                        <button type="button" aria-label={`Actions for ${dataset.name}`} aria-haspopup="menu" aria-expanded={openActionsId === dataset.id} onClick={() => setOpenActionsId((current) => current === dataset.id ? null : dataset.id)} className="grid size-8 place-items-center rounded-lg text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8293ed]"><MoreHorizontal aria-hidden="true" className="size-4" /></button>
                        {openActionsId === dataset.id && (
                          <div role="menu" aria-label={`${dataset.name} actions`} className="absolute top-full right-0 z-20 mt-1 w-40 rounded-lg border border-slate-200 bg-white p-1 text-left shadow-[0_10px_30px_rgba(24,39,75,0.12)]">
                            <Link role="menuitem" href={`/data-sources/${dataset.id}`} onClick={() => setOpenActionsId(null)} className="flex items-center gap-2 rounded-md px-2.5 py-2 text-[11px] text-slate-700 transition hover:bg-slate-50"><Eye aria-hidden="true" className="size-3.5 text-slate-400" />Preview data</Link>
                            <button role="menuitem" type="button" onClick={() => confirmDelete(dataset)} className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-[11px] text-rose-600 transition hover:bg-rose-50"><Trash2 aria-hidden="true" className="size-3.5" />Delete dataset</button>
                          </div>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
