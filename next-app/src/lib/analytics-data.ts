export type AnalyticsDateRange = "90D" | "6M" | "YTD" | "12M";

export interface MonthlyAnalyticsPoint {
  month: string;
  revenue: number;
  priorRevenue: number;
  expenses: number;
  profit: number;
  priorProfit: number;
  orders: number;
  grossMargin: number;
  revenueGrowth: number;
}

export interface ProductAnalyticsMetric {
  name: string;
  unitsSold: number;
  revenue: number;
  profit: number;
  margin: number;
  change: number;
  status: "Top performer" | "On track" | "Needs attention";
}

export interface RegionAnalyticsMetric {
  name: string;
  revenue: number;
  profit: number;
  share: number;
  color: string;
}

export interface ExpenseCategoryMetric {
  name: string;
  value: number;
  color: string;
}

export interface CustomerSegmentMetric {
  name: string;
  customers: number;
  share: number;
  color: string;
}

export const analyticsDatasetId = "sales-2026";
export const analyticsDatasetName = "Sales_2026.csv";

// USD values are in thousands unless a card explicitly formats them as dollars.
const monthlySource = [
  ["Jan", 579, 362, 83, 42.1, 8.4], ["Feb", 601, 375, 87, 42.0, 8.9],
  ["Mar", 627, 387, 93, 41.8, 9.2], ["Apr", 607, 377, 89, 41.9, 8.7],
  ["May", 670, 408, 100, 41.5, 10.4], ["Jun", 703, 426, 104, 41.4, 11.1],
  ["Jul", 687, 417, 102, 41.1, 10.2], ["Aug", 738, 443, 111, 40.8, 11.7],
  ["Sep", 774, 459, 118, 40.6, 12.2], ["Oct", 762, 453, 114, 40.4, 11.8],
  ["Nov", 816, 478, 126, 40.2, 13.4], ["Dec", 856, 495, 133, 39.8, 14.6],
] as const;

export const monthlyAnalytics: MonthlyAnalyticsPoint[] = monthlySource.map(([month, revenue, expenses, profit, grossMargin, revenueGrowth]) => ({
  month,
  revenue,
  priorRevenue: Math.round(revenue / 1.128),
  expenses,
  profit,
  priorProfit: Math.round(profit / 1.094),
  orders: revenue,
  grossMargin,
  revenueGrowth,
}));

export const productAnalytics: ProductAnalyticsMetric[] = [
  { name: "Luma Arc Lamp", unitsSold: 2_140, revenue: 1_240_000, profit: 520_800, margin: 42.0, change: 22.4, status: "Top performer" },
  { name: "Cloud Desk", unitsSold: 1_600, revenue: 1_120_000, profit: 478_400, margin: 42.7, change: 16.8, status: "Top performer" },
  { name: "Nova Lounge Chair", unitsSold: 1_420, revenue: 990_000, profit: 324_720, margin: 32.8, change: -7.2, status: "Needs attention" },
  { name: "Morrow Side Table", unitsSold: 1_340, revenue: 850_000, profit: 336_600, margin: 39.6, change: 6.5, status: "On track" },
  { name: "Sora Floor Mirror", unitsSold: 1_000, revenue: 740_000, profit: 310_260, margin: 41.9, change: 11.3, status: "Top performer" },
  { name: "Halo Floor Lamp", unitsSold: 920, revenue: 680_000, profit: 246_160, margin: 36.2, change: -1.8, status: "On track" },
];

export const regionAnalytics: RegionAnalyticsMetric[] = [
  { name: "West", revenue: 2_740, profit: 410, share: 32.5, color: "#526de5" },
  { name: "Northeast", revenue: 2_190, profit: 338, share: 26.0, color: "#8972e8" },
  { name: "South", revenue: 1_940, profit: 292, share: 23.0, color: "#35a59a" },
  { name: "Midwest", revenue: 1_550, profit: 220, share: 18.5, color: "#bdc7dc" },
];

export const expenseCategories: ExpenseCategoryMetric[] = [
  { name: "Fulfillment", value: 1_465, color: "#526de5" },
  { name: "Payroll", value: 1_210, color: "#8972e8" },
  { name: "Marketing", value: 840, color: "#35a59a" },
  { name: "Occupancy", value: 590, color: "#d5a34b" },
  { name: "Technology", value: 515, color: "#6c8fb5" },
  { name: "Other", value: 460, color: "#cbd3e2" },
];

export const customerSegments: CustomerSegmentMetric[] = [
  { name: "Returning", customers: 5_680, share: 67.5, color: "#526de5" },
  { name: "New", customers: 2_140, share: 25.4, color: "#35a59a" },
  { name: "At risk", customers: 600, share: 7.1, color: "#d5a34b" },
];

export const customerSummary = {
  totalCustomers: 8_420,
  newCustomers: 2_140,
  returningCustomers: 5_680,
  averageCustomerValue: 1_077,
};

export function getRangePoints(range: AnalyticsDateRange) {
  if (range === "90D") return monthlyAnalytics.slice(-3);
  if (range === "6M") return monthlyAnalytics.slice(-6);
  return monthlyAnalytics;
}

export function getPreviousRangePoints(range: AnalyticsDateRange) {
  const count = range === "90D" ? 3 : range === "6M" ? 6 : 12;
  return monthlyAnalytics.slice(0, count).map((point) => ({
    ...point,
    month: point.month,
    revenue: point.priorRevenue,
    profit: point.priorProfit,
    expenses: Math.round(point.expenses / 1.042),
  }));
}

export function sumBy<T>(items: T[], selector: (item: T) => number) {
  return items.reduce((total, item) => total + selector(item), 0);
}

export function formatMoney(value: number, compact = false) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    notation: compact ? "compact" : "standard",
    maximumFractionDigits: compact ? 2 : 0,
  }).format(value);
}
