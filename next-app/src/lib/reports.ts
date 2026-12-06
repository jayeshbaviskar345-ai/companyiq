import { companyIqFetch, type DatasetListResponse } from "@/lib/ai-analyst";

export interface ReportMetadata {
  report_id: string;
  dataset_id: string;
  original_filename: string;
  generated_at: string;
  analysis_date: string;
  file_size: number;
  report_type: "executive_pdf";
}

export interface ReportListResponse {
  dataset_id: string;
  total: number;
  items: ReportMetadata[];
}

export function reportDownloadUrl(datasetId: string, reportId: string): string {
  return `/api/companyiq/datasets/${encodeURIComponent(datasetId)}/reports/${encodeURIComponent(reportId)}/download`;
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export async function loadReports(datasetId: string): Promise<ReportListResponse> {
  return companyIqFetch<ReportListResponse>(`datasets/${datasetId}/reports`);
}

export async function loadDatasets(): Promise<DatasetListResponse> {
  return companyIqFetch<DatasetListResponse>("datasets");
}
