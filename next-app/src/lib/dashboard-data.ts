export interface RevenuePoint {
  month: string;
  revenue: number;
  profit: number;
  expenses: number;
}

export interface RegionRevenue {
  name: string;
  revenue: number;
  share: number;
  color: string;
}

export interface ProductMetric {
  name: string;
  category: string;
  revenue: number;
  change: number;
}

export type InsightCategory = "Opportunity" | "Product health" | "Cost watch";

export interface BusinessInsight {
  id: string;
  category: InsightCategory;
  title: string;
  description: string;
  metric: string;
  metricLabel: string;
}

export interface ActivityItem {
  id: string;
  kind: "dataset" | "report";
  title: string;
  detail: string;
  time: string;
}

export const revenueTrend: RevenuePoint[] = [
  { month: "Jan", revenue: 579, profit: 83, expenses: 362 },
  { month: "Feb", revenue: 601, profit: 87, expenses: 375 },
  { month: "Mar", revenue: 627, profit: 93, expenses: 387 },
  { month: "Apr", revenue: 607, profit: 89, expenses: 377 },
  { month: "May", revenue: 670, profit: 100, expenses: 408 },
  { month: "Jun", revenue: 703, profit: 104, expenses: 426 },
  { month: "Jul", revenue: 687, profit: 102, expenses: 417 },
  { month: "Aug", revenue: 738, profit: 111, expenses: 443 },
  { month: "Sep", revenue: 774, profit: 118, expenses: 459 },
  { month: "Oct", revenue: 762, profit: 114, expenses: 453 },
  { month: "Nov", revenue: 816, profit: 126, expenses: 478 },
  { month: "Dec", revenue: 856, profit: 133, expenses: 495 },
];

export const regionRevenue: RegionRevenue[] = [
  { name: "West", revenue: 2.74, share: 32.5, color: "#526de5" },
  { name: "Northeast", revenue: 2.19, share: 26, color: "#8b7ae8" },
  { name: "South", revenue: 1.94, share: 23, color: "#35a59a" },
  { name: "Midwest", revenue: 1.55, share: 18.5, color: "#bdc7dc" },
];

export const topProducts: ProductMetric[] = [
  { name: "Luma Arc Lamp", category: "Lighting", revenue: 624, change: 22.4 },
  { name: "Cloud Desk", category: "Workspace", revenue: 512, change: 16.8 },
  { name: "Nova Lounge Chair", category: "Seating", revenue: 438, change: 11.2 },
  { name: "Cove Side Table", category: "Furniture", revenue: 362, change: 6.5 },
  { name: "Halo Floor Lamp", category: "Lighting", revenue: 305, change: 3.1 },
];

export const businessInsights: BusinessInsight[] = [
  {
    id: "west-growth",
    category: "Opportunity",
    title: "West region has room to scale",
    description: "Revenue is accelerating faster than the company average, while the region remains under one-third of sales.",
    metric: "+18.6%",
    metricLabel: "regional revenue growth",
  },
  {
    id: "nova-product",
    category: "Product health",
    title: "Nova Lounge Chair is losing momentum",
    description: "Sales softened for a second month despite steady category demand. Review pricing and recent stock availability.",
    metric: "−7.2%",
    metricLabel: "monthly unit sales",
  },
  {
    id: "fulfillment-costs",
    category: "Cost watch",
    title: "Fulfillment costs are trending up",
    description: "Operating costs have outpaced sales in two of the last six months, led by shipping and handling.",
    metric: "+9.1%",
    metricLabel: "quarterly cost increase",
  },
];

export const recentActivity: ActivityItem[] = [
  {
    id: "orders-q4",
    kind: "dataset",
    title: "Q4_orders_export.csv",
    detail: "Dataset uploaded by Jayesh",
    time: "Today, 9:42 AM",
  },
  {
    id: "exec-report",
    kind: "report",
    title: "Monthly executive report",
    detail: "PDF report generated",
    time: "Yesterday, 4:18 PM",
  },
  {
    id: "inventory",
    kind: "dataset",
    title: "Inventory_snapshot.xlsx",
    detail: "Dataset refreshed · 8,420 rows",
    time: "Dec 3, 11:06 AM",
  },
  {
    id: "regional-report",
    kind: "report",
    title: "Regional performance · Nov",
    detail: "PDF report generated",
    time: "Dec 2, 2:31 PM",
  },
];

export interface KpiMetric {
  id: string;
  label: string;
  value: string;
  change: string;
  direction: "up" | "down";
  comparison: string;
  trend: number[];
  accent: string;
}

export const kpiMetrics: KpiMetric[] = [
  { id: "revenue", label: "Total revenue", value: "$8.42M", change: "+12.8%", direction: "up", comparison: "vs previous quarter", trend: [18, 23, 21, 30, 27, 35, 32, 43, 40, 51], accent: "#526de5" },
  { id: "profit", label: "Net profit", value: "$1.26M", change: "+9.4%", direction: "up", comparison: "vs previous quarter", trend: [20, 22, 19, 30, 29, 33, 31, 40, 38, 48], accent: "#35a59a" },
  { id: "growth", label: "Revenue growth", value: "12.8%", change: "+2.4 pts", direction: "up", comparison: "vs previous quarter", trend: [20, 18, 25, 23, 31, 29, 36, 35, 41, 52], accent: "#8972e8" },
  { id: "expenses", label: "Operating expenses", value: "$5.08M", change: "+4.2%", direction: "down", comparison: "vs previous quarter", trend: [45, 42, 38, 40, 34, 36, 29, 31, 24, 20], accent: "#d39246" },
];
