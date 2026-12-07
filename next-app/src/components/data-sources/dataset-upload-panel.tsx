"use client";

import { useEffect, useRef, useState, type ChangeEvent, type DragEvent } from "react";
import { AlertCircle, CheckCircle2, CloudOff, FileCheck2, FileSpreadsheet, FileText, HardDrive, LoaderCircle, Upload, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { formatFileSize, type DatasetFileFormat } from "@/lib/dataset-data";
import { type DatasetMetadata } from "@/lib/ai-analyst";

const MAX_FILE_SIZE_BYTES = 25 * 1_024 * 1_024;
const LOCAL_INSPECTION_BYTES = 512 * 1_024;
const ACCEPTED_EXTENSIONS: Record<string, DatasetFileFormat> = {
  csv: "CSV",
  xlsx: "XLSX",
  xls: "XLS",
};

type LocalCheckState = "checking" | "valid" | "invalid";

interface LocalFileSelection {
  file: File;
  format: DatasetFileFormat | null;
  state: LocalCheckState;
  progress: number;
  message?: string;
}

interface DatasetUploadPanelProps {
  onCancel: () => void;
  onUploaded: (dataset: DatasetMetadata) => void;
}

function getFormat(fileName: string): DatasetFileFormat | null {
  const extension = fileName.split(".").pop()?.toLowerCase();
  return extension ? ACCEPTED_EXTENSIONS[extension] ?? null : null;
}

export function DatasetUploadPanel({ onCancel, onUploaded }: DatasetUploadPanelProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const readerRef = useRef<FileReader | null>(null);
  const [selection, setSelection] = useState<LocalFileSelection | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  useEffect(() => () => {
    const reader = readerRef.current;
    if (reader?.readyState === FileReader.LOADING) reader.abort();
  }, []);

  function stopLocalInspection() {
    const reader = readerRef.current;
    if (reader) {
      reader.onprogress = null;
      reader.onload = null;
      reader.onerror = null;
      reader.onabort = null;
      if (reader.readyState === FileReader.LOADING) reader.abort();
      readerRef.current = null;
    }
  }

  function clearSelection() {
    stopLocalInspection();
    setSelection(null);
    if (inputRef.current) inputRef.current.value = "";
    setUploadError(null);
  }

  async function uploadSelection() {
    if (!selection || selection.state !== "valid" || isUploading) return;
    setIsUploading(true);
    setUploadError(null);
    try {
      const formData = new FormData();
      formData.append("file", selection.file);
      const response = await fetch("/api/companyiq/datasets/upload", {
        method: "POST",
        body: formData,
        cache: "no-store",
      });
      const payload = await response.json().catch(() => null);
      if (!response.ok) {
        throw new Error(typeof payload?.message === "string" ? payload.message : `Upload failed with status ${response.status}.`);
      }
      onUploaded(payload as DatasetMetadata);
      clearSelection();
      onCancel();
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : "The dataset could not be uploaded.");
    } finally {
      setIsUploading(false);
    }
  }

  function selectFile(file: File) {
    stopLocalInspection();
    const format = getFormat(file.name);

    if (!format) {
      setSelection({ file, format: null, state: "invalid", progress: 0, message: "Choose a CSV, XLSX, or XLS file." });
      return;
    }
    if (file.size === 0) {
      setSelection({ file, format, state: "invalid", progress: 0, message: "This file is empty. Choose a file with content." });
      return;
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      setSelection({ file, format, state: "invalid", progress: 0, message: "This file exceeds the 25 MB per-file limit." });
      return;
    }

    setSelection({ file, format, state: "checking", progress: 0 });
    const reader = new FileReader();
    readerRef.current = reader;
    reader.onprogress = (event) => {
      if (!event.lengthComputable) return;
      const progress = Math.min(92, Math.round((event.loaded / event.total) * 92));
      setSelection((current) => current?.file === file ? { ...current, progress } : current);
    };
    reader.onload = () => {
      readerRef.current = null;
      setSelection((current) => current?.file === file
        ? { ...current, state: "valid", progress: 100, message: "File type and size look good. A small sample was read on this device only." }
        : current);
    };
    reader.onerror = () => {
      readerRef.current = null;
      setSelection((current) => current?.file === file
        ? { ...current, state: "invalid", progress: 0, message: "This browser could not read the selected file locally. Try another file." }
        : current);
    };
    reader.readAsArrayBuffer(file.slice(0, Math.min(LOCAL_INSPECTION_BYTES, file.size)));
  }

  function handleInputChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    if (file) selectFile(file);
    event.currentTarget.value = "";
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file) selectFile(file);
  }

  const FileIcon = selection?.format === "CSV" ? FileText : FileSpreadsheet;

  return (
    <Card className="overflow-hidden border-[#dfe5f0] bg-white shadow-[0_8px_28px_rgba(24,39,75,0.06)]">
      <div className="flex flex-col gap-3 border-b border-slate-100 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div className="flex items-start gap-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-[#eef1ff] text-[#526de5]"><Upload aria-hidden="true" className="size-4" /></span>
          <div>
            <h3 className="text-sm font-semibold text-[#17233d]">Select a dataset</h3>
            <p className="mt-1 text-[11px] text-slate-500">Choose a spreadsheet for local file checks. Nothing is sent to a server.</p>
          </div>
        </div>
        <Button type="button" variant="ghost" size="sm" className="self-end text-slate-500 sm:self-auto" onClick={onCancel}>
          <X aria-hidden="true" className="size-3.5" />Cancel
        </Button>
      </div>

      <div className="space-y-4 p-5 sm:p-6">
        <input
          ref={inputRef}
          className="sr-only"
          type="file"
          accept=".csv,.xlsx,.xls,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.ms-excel"
          aria-label="Choose CSV, XLSX, or XLS dataset"
          onChange={handleInputChange}
        />

        <div
          onDragEnter={(event) => { event.preventDefault(); setIsDragging(true); }}
          onDragOver={(event) => { event.preventDefault(); setIsDragging(true); }}
          onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setIsDragging(false); }}
          onDrop={handleDrop}
          className={`rounded-xl border border-dashed px-5 py-8 text-center transition-colors sm:px-8 ${isDragging ? "border-[#526de5] bg-[#f5f6ff]" : "border-slate-300 bg-slate-50/60 hover:border-[#9aa8ed] hover:bg-[#fafaff]"}`}
        >
          <span className="mx-auto grid size-11 place-items-center rounded-xl border border-slate-200 bg-white text-slate-500 shadow-sm"><HardDrive aria-hidden="true" className="size-5" /></span>
          <p className="mt-3 text-sm font-medium text-slate-800">Drag and drop your file here</p>
          <p className="mt-1 text-[11px] text-slate-500">or choose a file from this device</p>
          <Button type="button" variant="outline" size="sm" className="mt-4 border-slate-200 bg-white" onClick={() => inputRef.current?.click()}>
            <Upload aria-hidden="true" className="size-3.5" />Browse files
          </Button>
          <p className="mt-4 text-[10px] text-slate-400">Supported formats: CSV, XLSX, XLS <span className="mx-1">·</span> Maximum file size: 25 MB</p>
        </div>

        {selection && (
          <div className={`rounded-xl border px-4 py-3 ${selection.state === "invalid" ? "border-rose-200 bg-rose-50/70" : "border-slate-200 bg-white"}`}>
            <div className="flex items-start gap-3">
              <span className={`mt-0.5 grid size-9 shrink-0 place-items-center rounded-lg ${selection.state === "invalid" ? "bg-rose-100 text-rose-600" : "bg-slate-100 text-slate-500"}`}><FileIcon aria-hidden="true" className="size-4" /></span>
              <div className="min-w-0 flex-1">
                <p className="break-all text-xs font-semibold text-slate-800">{selection.file.name}</p>
                <p className="mt-1 text-[10px] text-slate-500">{selection.format ?? "Unknown format"} <span className="mx-1">·</span> {formatFileSize(selection.file.size)}</p>
              </div>
              <Button type="button" variant="ghost" size="icon" className="size-8 shrink-0 text-slate-400 hover:text-slate-700" aria-label={`Remove ${selection.file.name}`} onClick={clearSelection}>
                <X aria-hidden="true" className="size-4" />
              </Button>
            </div>
            {selection.state === "checking" && (
              <div className="mt-3">
                <div className="mb-1.5 flex items-center justify-between text-[10px] text-slate-500"><span className="inline-flex items-center gap-1.5"><LoaderCircle aria-hidden="true" className="size-3 animate-spin text-[#526de5]" />Checking a sample locally</span><span>{selection.progress}%</span></div>
                <div role="progressbar" aria-label="Local file inspection" aria-valuemin={0} aria-valuemax={100} aria-valuenow={selection.progress} className="h-1.5 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-[#526de5] transition-[width] duration-150" style={{ width: `${selection.progress}%` }} /></div>
              </div>
            )}
            {selection.state !== "checking" && (
              <div className={`mt-3 flex items-start gap-2 rounded-lg px-2.5 py-2 text-[10px] leading-4 ${selection.state === "valid" ? "bg-emerald-50 text-emerald-800" : "bg-rose-100/70 text-rose-800"}`}>
                {selection.state === "valid" ? <CheckCircle2 aria-hidden="true" className="mt-0.5 size-3.5 shrink-0" /> : <AlertCircle aria-hidden="true" className="mt-0.5 size-3.5 shrink-0" />}
                <span>{selection.message}</span>
              </div>
            )}
            {selection.state === "valid" && (
              <div className="mt-3">
                <div className="mb-1.5 flex items-center justify-between text-[10px] text-emerald-800"><span className="inline-flex items-center gap-1.5"><FileCheck2 aria-hidden="true" className="size-3.5" />Local validation complete</span><span>100%</span></div>
                <div role="progressbar" aria-label="Local file validation complete" aria-valuemin={0} aria-valuemax={100} aria-valuenow={100} className="h-1.5 overflow-hidden rounded-full bg-emerald-100"><div className="h-full w-full rounded-full bg-emerald-500" /></div>
              </div>
            )}
          </div>
        )}

        <div className="flex flex-col gap-3 rounded-lg border border-[#e9edfa] bg-[#f8f9ff] px-3.5 py-3 sm:flex-row sm:items-start">
          <CloudOff aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-[#526de5]" />
          <p className="text-[10px] leading-4 text-slate-600"><strong className="font-semibold text-slate-700">Server upload.</strong> The file is checked in your browser, then sent to the CompanyIQ API for validation, analysis, and dataset storage.</p>
        </div>

        {uploadError && <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-3 text-[10px] leading-4 text-rose-800"><strong className="font-semibold">Upload failed.</strong> {uploadError}</div>}

        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          {selection && <Button type="button" variant="outline" size="sm" className="border-slate-200 text-slate-600" onClick={clearSelection}>Remove file</Button>}
          <Button type="button" variant="outline" size="sm" className="border-slate-200" onClick={onCancel}>Cancel</Button>
          <Button type="button" size="sm" className="bg-[#526de5] hover:bg-[#425bd1]" disabled={!selection || selection.state !== "valid" || isUploading} onClick={uploadSelection}>
            {isUploading ? <LoaderCircle aria-hidden="true" className="size-3.5 animate-spin" /> : <Upload aria-hidden="true" className="size-3.5" />}
            {isUploading ? "Uploading…" : "Upload dataset"}
          </Button>
        </div>
      </div>
    </Card>
  );
}
