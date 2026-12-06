export type QualityStatus = "Healthy" | "Warning" | "Critical";
export type QualityRecommendationKind = "missing" | "duplicates" | "outliers" | "formats";

export interface ColumnQualityMetric {
  name: string;
  dataType: string;
  totalRecords: number;
  missingValues: number;
  uniqueValues: number;
  outlierCount: number;
  status: QualityStatus;
}

export interface QualityRecommendation {
  id: string;
  kind: QualityRecommendationKind;
  description: string;
  affectedColumn: string;
  affectedRecords: number;
  suggestedAction: string;
}

export interface QualityTrendPoint {
  date: string;
  score: number;
}

export interface DataQualityProfile {
  datasetId: string;
  datasetName: string;
  analyzedRecords: number;
  overallScore: number;
  duplicateRecords: number;
  duplicateGroups: number;
  formatIssues: number;
  columns: ColumnQualityMetric[];
  trend: QualityTrendPoint[];
  recommendations: QualityRecommendation[];
}

export const dataQualityProfiles: Record<string, DataQualityProfile> = {
  "sales-2026": {
    datasetId: "sales-2026",
    datasetName: "Sales_2026.csv",
    analyzedRecords: 8_420,
    overallScore: 88,
    duplicateRecords: 106,
    duplicateGroups: 51,
    formatIssues: 18,
    columns: [
      { name: "Order ID", dataType: "Text", totalRecords: 8_420, missingValues: 0, uniqueValues: 8_314, outlierCount: 0, status: "Warning" },
      { name: "Order Date", dataType: "Date", totalRecords: 8_420, missingValues: 24, uniqueValues: 685, outlierCount: 0, status: "Warning" },
      { name: "Region", dataType: "Category", totalRecords: 8_420, missingValues: 42, uniqueValues: 4, outlierCount: 0, status: "Warning" },
      { name: "Product", dataType: "Category", totalRecords: 8_420, missingValues: 0, uniqueValues: 12, outlierCount: 0, status: "Healthy" },
      { name: "Units", dataType: "Integer", totalRecords: 8_420, missingValues: 18, uniqueValues: 46, outlierCount: 31, status: "Warning" },
      { name: "Net Sales", dataType: "Currency (USD)", totalRecords: 8_420, missingValues: 73, uniqueValues: 3_890, outlierCount: 24, status: "Critical" },
      { name: "Gross Margin", dataType: "Percentage", totalRecords: 8_420, missingValues: 0, uniqueValues: 540, outlierCount: 9, status: "Warning" },
    ],
    trend: [
      { date: "Jul", score: 81 }, { date: "Aug", score: 82 }, { date: "Sep", score: 84 },
      { date: "Oct", score: 83 }, { date: "Nov", score: 86 }, { date: "Dec", score: 88 },
    ],
    recommendations: [
      { id: "sales-missing-region", kind: "missing", description: "Blank region assignments are limiting regional comparisons.", affectedColumn: "Region", affectedRecords: 42, suggestedAction: "Backfill from shipping address when available; otherwise label as Unassigned." },
      { id: "sales-order-duplicates", kind: "duplicates", description: "Repeated order IDs may overstate transaction volume.", affectedColumn: "Order ID", affectedRecords: 106, suggestedAction: "Review each duplicate group against its source order before keeping one row." },
      { id: "sales-value-outliers", kind: "outliers", description: "A small number of order values sit well outside the typical sales range.", affectedColumn: "Net Sales", affectedRecords: 24, suggestedAction: "Compare flagged amounts with the original invoices; retain valid high-value orders." },
      { id: "sales-date-formats", kind: "formats", description: "Order dates include inconsistent representations.", affectedColumn: "Order Date", affectedRecords: 18, suggestedAction: "Normalize valid dates to YYYY-MM-DD after checking ambiguous entries." },
    ],
  },
  "customer-analytics": {
    datasetId: "customer-analytics",
    datasetName: "Customer_Analytics.xlsx",
    analyzedRecords: 5_120,
    overallScore: 82,
    duplicateRecords: 108,
    duplicateGroups: 49,
    formatIssues: 32,
    columns: [
      { name: "Customer ID", dataType: "Text", totalRecords: 5_120, missingValues: 0, uniqueValues: 5_012, outlierCount: 0, status: "Critical" },
      { name: "Segment", dataType: "Category", totalRecords: 5_120, missingValues: 16, uniqueValues: 5, outlierCount: 0, status: "Healthy" },
      { name: "Region", dataType: "Category", totalRecords: 5_120, missingValues: 22, uniqueValues: 4, outlierCount: 0, status: "Warning" },
      { name: "Lifetime Value", dataType: "Currency (USD)", totalRecords: 5_120, missingValues: 46, uniqueValues: 2_410, outlierCount: 23, status: "Warning" },
      { name: "Orders", dataType: "Integer", totalRecords: 5_120, missingValues: 8, uniqueValues: 32, outlierCount: 18, status: "Healthy" },
      { name: "Last Purchase", dataType: "Date", totalRecords: 5_120, missingValues: 67, uniqueValues: 482, outlierCount: 0, status: "Critical" },
      { name: "Churn Risk", dataType: "Percentage", totalRecords: 5_120, missingValues: 52, uniqueValues: 984, outlierCount: 46, status: "Warning" },
      { name: "Acquisition Channel", dataType: "Category", totalRecords: 5_120, missingValues: 0, uniqueValues: 7, outlierCount: 0, status: "Healthy" },
      { name: "Satisfaction Score", dataType: "Decimal", totalRecords: 5_120, missingValues: 9, uniqueValues: 42, outlierCount: 0, status: "Warning" },
    ],
    trend: [
      { date: "Jul", score: 77 }, { date: "Aug", score: 78 }, { date: "Sep", score: 80 },
      { date: "Oct", score: 79 }, { date: "Nov", score: 81 }, { date: "Dec", score: 82 },
    ],
    recommendations: [
      { id: "customer-missing-purchase", kind: "missing", description: "Missing purchase dates make recency and churn assessments less reliable.", affectedColumn: "Last Purchase", affectedRecords: 67, suggestedAction: "Recover from order history; leave unresolved dates explicitly unknown." },
      { id: "customer-duplicates", kind: "duplicates", description: "Duplicate customer IDs can split a customer's history across rows.", affectedColumn: "Customer ID", affectedRecords: 108, suggestedAction: "Review duplicate customer records and merge only when identity fields match." },
      { id: "customer-ltv-outliers", kind: "outliers", description: "A handful of lifetime values are unusually high for their segment.", affectedColumn: "Lifetime Value", affectedRecords: 23, suggestedAction: "Check currency units and order aggregation before excluding any value." },
      { id: "customer-date-formats", kind: "formats", description: "Purchase dates arrive in more than one date format.", affectedColumn: "Last Purchase", affectedRecords: 32, suggestedAction: "Standardize valid values to YYYY-MM-DD and route ambiguous dates for review." },
    ],
  },
  "inventory-report": {
    datasetId: "inventory-report",
    datasetName: "Inventory_Report.xlsx",
    analyzedRecords: 1_860,
    overallScore: 94,
    duplicateRecords: 21,
    duplicateGroups: 10,
    formatIssues: 7,
    columns: [
      { name: "SKU", dataType: "Text", totalRecords: 1_860, missingValues: 0, uniqueValues: 1_839, outlierCount: 0, status: "Warning" },
      { name: "Product", dataType: "Text", totalRecords: 1_860, missingValues: 0, uniqueValues: 264, outlierCount: 0, status: "Healthy" },
      { name: "Warehouse", dataType: "Category", totalRecords: 1_860, missingValues: 3, uniqueValues: 6, outlierCount: 0, status: "Healthy" },
      { name: "Available Units", dataType: "Integer", totalRecords: 1_860, missingValues: 12, uniqueValues: 140, outlierCount: 21, status: "Warning" },
      { name: "Reorder Point", dataType: "Integer", totalRecords: 1_860, missingValues: 4, uniqueValues: 36, outlierCount: 7, status: "Healthy" },
      { name: "Unit Cost", dataType: "Currency (USD)", totalRecords: 1_860, missingValues: 8, uniqueValues: 216, outlierCount: 10, status: "Warning" },
      { name: "Last Restocked", dataType: "Date", totalRecords: 1_860, missingValues: 9, uniqueValues: 182, outlierCount: 0, status: "Warning" },
      { name: "Stock Status", dataType: "Category", totalRecords: 1_860, missingValues: 0, uniqueValues: 4, outlierCount: 0, status: "Healthy" },
    ],
    trend: [
      { date: "Jul", score: 89 }, { date: "Aug", score: 91 }, { date: "Sep", score: 90 },
      { date: "Oct", score: 92 }, { date: "Nov", score: 93 }, { date: "Dec", score: 94 },
    ],
    recommendations: [
      { id: "inventory-missing-qty", kind: "missing", description: "Some stock counts are missing and may affect reorder planning.", affectedColumn: "Available Units", affectedRecords: 12, suggestedAction: "Reconcile with the latest warehouse count before restocking." },
      { id: "inventory-duplicates", kind: "duplicates", description: "Repeated SKU and warehouse pairs may double-count stock.", affectedColumn: "SKU", affectedRecords: 21, suggestedAction: "Compare warehouse location and snapshot time before removing a row." },
      { id: "inventory-qty-outliers", kind: "outliers", description: "Several stock counts are outside the usual range for their category.", affectedColumn: "Available Units", affectedRecords: 21, suggestedAction: "Verify counts with inventory movements and cycle-count records." },
      { id: "inventory-date-formats", kind: "formats", description: "A few restock dates use inconsistent date formats.", affectedColumn: "Last Restocked", affectedRecords: 7, suggestedAction: "Normalize unambiguous dates and review values with unclear day/month order." },
    ],
  },
  "marketing-performance": {
    datasetId: "marketing-performance",
    datasetName: "Marketing_Performance.csv",
    analyzedRecords: 2_480,
    overallScore: 86,
    duplicateRecords: 34,
    duplicateGroups: 16,
    formatIssues: 24,
    columns: [
      { name: "Campaign ID", dataType: "Text", totalRecords: 2_480, missingValues: 0, uniqueValues: 2_446, outlierCount: 0, status: "Warning" },
      { name: "Campaign", dataType: "Text", totalRecords: 2_480, missingValues: 0, uniqueValues: 74, outlierCount: 0, status: "Healthy" },
      { name: "Channel", dataType: "Category", totalRecords: 2_480, missingValues: 14, uniqueValues: 7, outlierCount: 0, status: "Warning" },
      { name: "Spend", dataType: "Currency (USD)", totalRecords: 2_480, missingValues: 38, uniqueValues: 1_165, outlierCount: 21, status: "Warning" },
      { name: "Impressions", dataType: "Integer", totalRecords: 2_480, missingValues: 17, uniqueValues: 2_020, outlierCount: 16, status: "Warning" },
      { name: "Clicks", dataType: "Integer", totalRecords: 2_480, missingValues: 9, uniqueValues: 980, outlierCount: 5, status: "Healthy" },
      { name: "Conversions", dataType: "Integer", totalRecords: 2_480, missingValues: 31, uniqueValues: 510, outlierCount: 9, status: "Warning" },
      { name: "Revenue", dataType: "Currency (USD)", totalRecords: 2_480, missingValues: 42, uniqueValues: 1_240, outlierCount: 27, status: "Critical" },
      { name: "ROAS", dataType: "Decimal", totalRecords: 2_480, missingValues: 28, uniqueValues: 456, outlierCount: 10, status: "Warning" },
      { name: "Start Date", dataType: "Date", totalRecords: 2_480, missingValues: 5, uniqueValues: 172, outlierCount: 0, status: "Healthy" },
    ],
    trend: [
      { date: "Jul", score: 79 }, { date: "Aug", score: 81 }, { date: "Sep", score: 82 },
      { date: "Oct", score: 83 }, { date: "Nov", score: 84 }, { date: "Dec", score: 86 },
    ],
    recommendations: [
      { id: "marketing-missing-channel", kind: "missing", description: "Unassigned channels make return comparisons harder to trust.", affectedColumn: "Channel", affectedRecords: 14, suggestedAction: "Map campaign source tags to the channel taxonomy, then review unmatched rows." },
      { id: "marketing-duplicates", kind: "duplicates", description: "Repeated campaign identifiers may inflate attributed performance.", affectedColumn: "Campaign ID", affectedRecords: 34, suggestedAction: "Compare channel and reporting window before merging duplicate campaign rows." },
      { id: "marketing-revenue-outliers", kind: "outliers", description: "Some attributed revenue values sit outside typical campaign ranges.", affectedColumn: "Revenue", affectedRecords: 27, suggestedAction: "Reconcile with the attribution export and inspect currency units." },
      { id: "marketing-date-formats", kind: "formats", description: "Campaign start dates use mixed date conventions.", affectedColumn: "Start Date", affectedRecords: 24, suggestedAction: "Normalize confirmed dates to YYYY-MM-DD before comparing campaign periods." },
    ],
  },
};

export function getQualityProfile(datasetId: string): DataQualityProfile {
  return dataQualityProfiles[datasetId] ?? dataQualityProfiles["sales-2026"];
}

export function getMissingTotal(profile: DataQualityProfile): number {
  return profile.columns.reduce((total, column) => total + column.missingValues, 0);
}

export function getOutlierTotal(profile: DataQualityProfile): number {
  return profile.columns.reduce((total, column) => total + column.outlierCount, 0);
}
