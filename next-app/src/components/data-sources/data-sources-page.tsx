"use client";

import { useEffect, useMemo, useState } from "react";
import { ArrowDownWideNarrow, CalendarDays, ChevronDown, Database, FileSpreadsheet, Search, Upload, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { DatasetTable } from "@/components/data-sources/dataset-table";
import { DatasetUploadPanel } from "@/components/data-sources/dataset-upload-panel";
import { sampleDatasets, type DatasetFileFormat, type DatasetProcessingStatus, type DatasetRecord } from "@/lib/dataset-data";
import { companyIqFetch, type DatasetListResponse, type DatasetMetadata } from "@/lib/ai-analyst";

function toDatasetRecord(dataset: DatasetMetadata): DatasetRecord {
  return {
    id: dataset.dataset_id,
    name: dataset.original_filename,
    format: dataset.file_format.toUpperCase() as DatasetFileFormat,
    sizeBytes: dataset.file_size,
    uploadedAt: dataset.uploaded_at,
    rows: dataset.total_rows,
    columns: dataset.total_columns,
    status: "ready",
  };
}

export function DataSourcesPage() {
  const [datasets, setDatasets] = useState<DatasetRecord[]>(() => [...sampleDatasets]);
  const [backendConnected, setBackendConnected] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const [formatFilter, setFormatFilter] = useState<DatasetFileFormat | "all">("all");
  const [statusFilter, setStatusFilter] = useState<DatasetProcessingStatus | "all">("all");
  const [dateSort, setDateSort] = useState<"newest" | "oldest">("newest");
  const [showUploader, setShowUploader] = useState(false);

  useEffect(() => {
    let active = true;
    companyIqFetch<DatasetListResponse>("datasets")
      .then((response) => {
        if (!active) return;
        setDatasets(response.items.map(toDatasetRecord));
        setBackendConnected(true);
      })
      .catch(() => {
        if (active) setBackendConnected(false);
      });
    return () => { active = false; };
  }, []);

  const filteredDatasets = useMemo(() => {
    const normalizedSearch = searchTerm.trim().toLowerCase();
    return datasets
      .filter((dataset) => {
        const matchesSearch = !normalizedSearch || dataset.name.toLowerCase().includes(normalizedSearch);
        const matchesFormat = formatFilter === "all" || dataset.format === formatFilter;
        const matchesStatus = statusFilter === "all" || dataset.status === statusFilter;
        return matchesSearch && matchesFormat && matchesStatus;
      })
      .sort((first, second) => {
        const comparison = new Date(first.uploadedAt).getTime() - new Date(second.uploadedAt).getTime();
        return dateSort === "newest" ? -comparison : comparison;
      });
  }, [datasets, formatFilter, searchTerm, statusFilter, dateSort]);

  async function deleteDataset(datasetId: string) {
    if (backendConnected && /^[a-f0-9]{32}$/.test(datasetId)) {
      try {
        await companyIqFetch<void>(`datasets/${datasetId}`, { method: "DELETE" });
      } catch {
        return;
      }
    }
    setDatasets((current) => current.filter((dataset) => dataset.id !== datasetId));
  }

  return (
    <div className="mx-auto w-full max-w-[1440px] space-y-5">
      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <div className="mb-2 flex items-center gap-2 text-[10px] font-semibold tracking-[0.13em] text-slate-400 uppercase"><Database aria-hidden="true" className="size-3.5 text-[#526de5]" />Data workspace</div>
          <h2 className="text-[25px] font-semibold tracking-[-0.045em] text-[#17233d] sm:text-[28px]">Data Sources</h2>
          <p className="mt-1.5 text-[12px] text-slate-500">Manage and analyze your company's datasets.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="inline-flex h-9 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-[11px] font-medium text-slate-600 shadow-[0_1px_2px_rgba(16,24,40,0.03)]"><FileSpreadsheet aria-hidden="true" className="size-3.5 text-slate-400" /><span className="tabular-nums">{datasets.length}</span>{datasets.length === 1 ? "dataset" : "datasets"}</span>
          <Button type="button" aria-expanded={showUploader} aria-controls="dataset-upload-panel" onClick={() => setShowUploader((current) => !current)} className="h-9 bg-[#526de5] text-[11px] shadow-[0_2px_5px_rgba(82,109,229,0.16)] hover:bg-[#425bd1]">
            {showUploader ? <X aria-hidden="true" className="size-3.5" /> : <Upload aria-hidden="true" className="size-3.5" />}
            {showUploader ? "Close uploader" : "Upload Dataset"}
          </Button>
        </div>
      </section>

      {showUploader && (
        <div id="dataset-upload-panel">
          <DatasetUploadPanel
            onCancel={() => setShowUploader(false)}
            onUploaded={(dataset) => {
              setBackendConnected(true);
              setDatasets((current) => [toDatasetRecord(dataset), ...current.filter((item) => item.id !== dataset.dataset_id)]);
            }}
          />
        </div>
      )}

      <Card className="overflow-visible border-slate-200/80 bg-white shadow-[0_3px_14px_rgba(24,39,75,0.035)]">
        <div className="flex flex-col gap-3 border-b border-slate-100 px-4 py-4 sm:px-5">
          <div className="flex flex-col justify-between gap-1 sm:flex-row sm:items-center">
            <div>
              <h3 className="text-sm font-semibold tracking-[-0.015em] text-[#17233d]">Workspace datasets</h3>
              <p className="mt-1 text-[10px] text-slate-500">Review source files, processing state, and sample records.</p>
            </div>
            <span className="text-[10px] text-slate-400">{datasets.length} total <span className="mx-1">·</span> {backendConnected ? "Connected to CompanyIQ API" : "Sample preview"}</span>
          </div>

          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-[minmax(220px,1.5fr)_minmax(135px,0.8fr)_minmax(155px,0.9fr)_minmax(155px,0.9fr)]">
            <div className="relative">
              <Search aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-3.5 -translate-y-1/2 text-slate-400" />
              <input type="search" aria-label="Search datasets" placeholder="Search datasets…" value={searchTerm} onChange={(event) => setSearchTerm(event.currentTarget.value)} className="h-9 w-full rounded-lg border border-slate-200 bg-white pr-9 pl-9 text-[11px] text-slate-700 outline-none placeholder:text-slate-400 transition focus:border-[#a5b0ee] focus:ring-2 focus:ring-[#eef1ff]" />
              {searchTerm && <button type="button" aria-label="Clear dataset search" onClick={() => setSearchTerm("")} className="absolute top-1/2 right-2.5 grid size-5 -translate-y-1/2 place-items-center rounded text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"><X aria-hidden="true" className="size-3" /></button>}
            </div>

            <label className="relative">
              <span className="sr-only">Filter by file format</span>
              <FileSpreadsheet aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-3.5 -translate-y-1/2 text-slate-400" />
              <select value={formatFilter} onChange={(event) => setFormatFilter(event.currentTarget.value as DatasetFileFormat | "all")} className="h-9 w-full appearance-none rounded-lg border border-slate-200 bg-white pr-8 pl-9 text-[11px] text-slate-600 outline-none transition focus:border-[#a5b0ee] focus:ring-2 focus:ring-[#eef1ff]">
                <option value="all">All formats</option><option value="CSV">CSV</option><option value="XLSX">XLSX</option><option value="XLS">XLS</option>
              </select>
              <ChevronDown aria-hidden="true" className="pointer-events-none absolute top-1/2 right-2.5 size-3.5 -translate-y-1/2 text-slate-400" />
            </label>

            <label className="relative">
              <span className="sr-only">Filter by processing status</span>
              <span aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-2 -translate-y-1/2 rounded-full bg-slate-300" />
              <select value={statusFilter} onChange={(event) => setStatusFilter(event.currentTarget.value as DatasetProcessingStatus | "all")} className="h-9 w-full appearance-none rounded-lg border border-slate-200 bg-white pr-8 pl-9 text-[11px] text-slate-600 outline-none transition focus:border-[#a5b0ee] focus:ring-2 focus:ring-[#eef1ff]">
                <option value="all">All statuses</option><option value="ready">Ready</option><option value="processing">Processing</option><option value="needs-review">Needs review</option>
              </select>
              <ChevronDown aria-hidden="true" className="pointer-events-none absolute top-1/2 right-2.5 size-3.5 -translate-y-1/2 text-slate-400" />
            </label>

            <label className="relative">
              <span className="sr-only">Sort by upload date</span>
              <CalendarDays aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-3.5 -translate-y-1/2 text-slate-400" />
              <select value={dateSort} onChange={(event) => setDateSort(event.currentTarget.value as "newest" | "oldest")} className="h-9 w-full appearance-none rounded-lg border border-slate-200 bg-white pr-8 pl-9 text-[11px] text-slate-600 outline-none transition focus:border-[#a5b0ee] focus:ring-2 focus:ring-[#eef1ff]">
                <option value="newest">Newest upload</option><option value="oldest">Oldest upload</option>
              </select>
              <ArrowDownWideNarrow aria-hidden="true" className="pointer-events-none absolute top-1/2 right-2.5 size-3.5 -translate-y-1/2 text-slate-400" />
            </label>
          </div>
        </div>

        <DatasetTable datasets={filteredDatasets} totalCount={datasets.length} onDelete={deleteDataset} />
      </Card>

      <p className="px-1 text-[10px] text-slate-400">{backendConnected ? "Datasets are loaded from the CompanyIQ API. Uploads are validated and analyzed by FastAPI." : "The API is not connected yet, so sample metadata is shown until the backend is deployed."}</p>
    </div>
  );
}
