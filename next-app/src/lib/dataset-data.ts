export type DatasetFileFormat = "CSV" | "XLSX" | "XLS";
export type DatasetProcessingStatus = "ready" | "processing" | "needs-review";
export type PreviewCellValue = string | number;

export interface DatasetRecord {
  id: string;
  name: string;
  format: DatasetFileFormat;
  sizeBytes: number;
  uploadedAt: string;
  rows: number;
  columns: number;
  status: DatasetProcessingStatus;
}

export interface DatasetPreviewColumn {
  name: string;
  dataType: string;
}

export interface DatasetPreview {
  datasetId: string;
  primaryKey: string;
  columns: DatasetPreviewColumn[];
  sampleRows: Array<Record<string, PreviewCellValue>>;
}

export const sampleDatasets: DatasetRecord[] = [
  {
    id: "sales-2026",
    name: "Sales_2026.csv",
    format: "CSV",
    sizeBytes: 2_516_582,
    uploadedAt: "2026-11-30T10:15:00Z",
    rows: 8_420,
    columns: 7,
    status: "ready",
  },
  {
    id: "customer-analytics",
    name: "Customer_Analytics.xlsx",
    format: "XLSX",
    sizeBytes: 6_082_355,
    uploadedAt: "2026-11-27T14:40:00Z",
    rows: 5_120,
    columns: 9,
    status: "ready",
  },
  {
    id: "inventory-report",
    name: "Inventory_Report.xlsx",
    format: "XLSX",
    sizeBytes: 1_310_720,
    uploadedAt: "2026-11-24T09:05:00Z",
    rows: 1_860,
    columns: 8,
    status: "processing",
  },
  {
    id: "marketing-performance",
    name: "Marketing_Performance.csv",
    format: "CSV",
    sizeBytes: 3_774_874,
    uploadedAt: "2026-11-19T16:25:00Z",
    rows: 2_480,
    columns: 10,
    status: "needs-review",
  },
];

export const datasetPreviews: Record<string, DatasetPreview> = {
  "sales-2026": {
    datasetId: "sales-2026",
    primaryKey: "Order ID",
    columns: [
      { name: "Order ID", dataType: "Text" },
      { name: "Order Date", dataType: "Date" },
      { name: "Region", dataType: "Text" },
      { name: "Product", dataType: "Text" },
      { name: "Units", dataType: "Integer" },
      { name: "Net Sales", dataType: "Currency (USD)" },
      { name: "Gross Margin", dataType: "Percentage" },
    ],
    sampleRows: [
      { "Order ID": "SO-260184", "Order Date": "2026-11-29", Region: "West", Product: "Luma Arc Lamp", Units: 3, "Net Sales": 897, "Gross Margin": "42.8%" },
      { "Order ID": "SO-260183", "Order Date": "2026-11-29", Region: "Northeast", Product: "Morrow Side Table", Units: 2, "Net Sales": 1_180, "Gross Margin": "38.2%" },
      { "Order ID": "SO-260182", "Order Date": "2026-11-28", Region: "South", Product: "Form Lounge Chair", Units: 1, "Net Sales": 1_249, "Gross Margin": "35.6%" },
      { "Order ID": "SO-260181", "Order Date": "2026-11-28", Region: "Midwest", Product: "Luma Arc Lamp", Units: 4, "Net Sales": 1_196, "Gross Margin": "43.1%" },
      { "Order ID": "SO-260180", "Order Date": "2026-11-27", Region: "West", Product: "Sora Floor Mirror", Units: 2, "Net Sales": 758, "Gross Margin": "39.4%" },
    ],
  },
  "customer-analytics": {
    datasetId: "customer-analytics",
    primaryKey: "Customer ID",
    columns: [
      { name: "Customer ID", dataType: "Text" },
      { name: "Segment", dataType: "Category" },
      { name: "Region", dataType: "Text" },
      { name: "Lifetime Value", dataType: "Currency (USD)" },
      { name: "Orders", dataType: "Integer" },
      { name: "Last Purchase", dataType: "Date" },
      { name: "Churn Risk", dataType: "Percentage" },
      { name: "Acquisition Channel", dataType: "Category" },
      { name: "Satisfaction Score", dataType: "Decimal" },
    ],
    sampleRows: [
      { "Customer ID": "CU-10482", Segment: "Loyalist", Region: "West", "Lifetime Value": 4_280, Orders: 18, "Last Purchase": "2026-11-28", "Churn Risk": "8.4%", "Acquisition Channel": "Organic search", "Satisfaction Score": 4.8 },
      { "Customer ID": "CU-10481", Segment: "At risk", Region: "Northeast", "Lifetime Value": 1_675, Orders: 7, "Last Purchase": "2026-09-16", "Churn Risk": "64.2%", "Acquisition Channel": "Paid social", "Satisfaction Score": 3.7 },
      { "Customer ID": "CU-10480", Segment: "New", Region: "South", "Lifetime Value": 620, Orders: 2, "Last Purchase": "2026-11-22", "Churn Risk": "12.1%", "Acquisition Channel": "Referral", "Satisfaction Score": 4.5 },
      { "Customer ID": "CU-10479", Segment: "High value", Region: "Midwest", "Lifetime Value": 6_940, Orders: 26, "Last Purchase": "2026-11-26", "Churn Risk": "5.3%", "Acquisition Channel": "Email", "Satisfaction Score": 4.9 },
    ],
  },
  "inventory-report": {
    datasetId: "inventory-report",
    primaryKey: "SKU",
    columns: [
      { name: "SKU", dataType: "Text" },
      { name: "Product", dataType: "Text" },
      { name: "Warehouse", dataType: "Category" },
      { name: "Available Units", dataType: "Integer" },
      { name: "Reorder Point", dataType: "Integer" },
      { name: "Unit Cost", dataType: "Currency (USD)" },
      { name: "Last Restocked", dataType: "Date" },
      { name: "Stock Status", dataType: "Category" },
    ],
    sampleRows: [
      { SKU: "LAL-204", Product: "Luma Arc Lamp", Warehouse: "Reno", "Available Units": 42, "Reorder Point": 28, "Unit Cost": 118, "Last Restocked": "2026-11-20", "Stock Status": "Healthy" },
      { SKU: "MST-110", Product: "Morrow Side Table", Warehouse: "Columbus", "Available Units": 17, "Reorder Point": 24, "Unit Cost": 184, "Last Restocked": "2026-11-12", "Stock Status": "Reorder soon" },
      { SKU: "FLC-031", Product: "Form Lounge Chair", Warehouse: "Dallas", "Available Units": 9, "Reorder Point": 16, "Unit Cost": 390, "Last Restocked": "2026-11-08", "Stock Status": "Low stock" },
      { SKU: "SFM-065", Product: "Sora Floor Mirror", Warehouse: "Reno", "Available Units": 31, "Reorder Point": 18, "Unit Cost": 142, "Last Restocked": "2026-11-18", "Stock Status": "Healthy" },
    ],
  },
  "marketing-performance": {
    datasetId: "marketing-performance",
    primaryKey: "Campaign ID",
    columns: [
      { name: "Campaign ID", dataType: "Text" },
      { name: "Campaign", dataType: "Text" },
      { name: "Channel", dataType: "Category" },
      { name: "Spend", dataType: "Currency (USD)" },
      { name: "Impressions", dataType: "Integer" },
      { name: "Clicks", dataType: "Integer" },
      { name: "Conversions", dataType: "Integer" },
      { name: "Revenue", dataType: "Currency (USD)" },
      { name: "ROAS", dataType: "Decimal" },
      { name: "Start Date", dataType: "Date" },
    ],
    sampleRows: [
      { "Campaign ID": "CMP-8261", Campaign: "Holiday Edit · Search", Channel: "Paid search", Spend: 18_420, Impressions: 402_800, Clicks: 16_114, Conversions: 684, Revenue: 96_440, ROAS: 5.24, "Start Date": "2026-11-01" },
      { "Campaign ID": "CMP-8260", Campaign: "Room to Unwind", Channel: "Email", Spend: 4_280, Impressions: 118_400, Clicks: 8_916, Conversions: 482, Revenue: 42_210, ROAS: 9.86, "Start Date": "2026-10-21" },
      { "Campaign ID": "CMP-8259", Campaign: "Objects in Focus", Channel: "Paid social", Spend: 12_860, Impressions: 286_300, Clicks: 9_120, Conversions: 310, Revenue: 28_460, ROAS: 2.21, "Start Date": "2026-10-14" },
      { "Campaign ID": "CMP-8258", Campaign: "A Softer Landing", Channel: "Affiliate", Spend: 6_040, Impressions: 152_800, Clicks: 6_824, Conversions: 392, Revenue: 38_820, ROAS: 6.43, "Start Date": "2026-10-03" },
    ],
  },
};

export function formatFileSize(sizeBytes: number): string {
  if (sizeBytes < 1_024) return `${sizeBytes} B`;
  const kilobytes = sizeBytes / 1_024;
  if (kilobytes < 1_024) return `${kilobytes.toFixed(0)} KB`;
  return `${(kilobytes / 1_024).toFixed(1)} MB`;
}

export function formatUploadedDate(value: string): string {
  return new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(value));
}

export function getStatusLabel(status: DatasetProcessingStatus): string {
  switch (status) {
    case "ready":
      return "Ready";
    case "processing":
      return "Processing";
    case "needs-review":
      return "Needs review";
  }
}
