export const company = {
  name: "Luma Living",
  industry: "Premium home furnishings",
  initials: "LL",
  period: "Q4 2025",
};

export const revenueTrend = [
  { month: "Jan", revenue: 318, profit: 54, expenses: 170 },
  { month: "Feb", revenue: 326, profit: 56, expenses: 176 },
  { month: "Mar", revenue: 336, profit: 58, expenses: 180 },
  { month: "Apr", revenue: 352, profit: 61, expenses: 184 },
  { month: "May", revenue: 365, profit: 63, expenses: 191 },
  { month: "Jun", revenue: 393, profit: 66, expenses: 202 },
  { month: "Jul", revenue: 386, profit: 68, expenses: 204 },
  { month: "Aug", revenue: 409, profit: 71, expenses: 212 },
  { month: "Sep", revenue: 445, profit: 81, expenses: 235 },
  { month: "Oct", revenue: 472, profit: 78, expenses: 238 },
  { month: "Nov", revenue: 493, profit: 82, expenses: 244 },
  { month: "Dec", revenue: 525, profit: 92, expenses: 250 },
];

export const quarterlyTrend = [
  { quarter: "Q1 '25", revenue: 980, profit: 168, expenses: 438 },
  { quarter: "Q2 '25", revenue: 1110, profit: 190, expenses: 498 },
  { quarter: "Q3 '25", revenue: 1240, profit: 232, expenses: 544 },
  { quarter: "Q4 '25", revenue: 1490, profit: 252, expenses: 660 },
];

export const regions = [
  { name: "North America", short: "N. America", revenue: 2100, growth: 17.8, color: "#4966e9" },
  { name: "EMEA", short: "EMEA", revenue: 1240, growth: 9.2, color: "#8972e8" },
  { name: "APAC", short: "APAC", revenue: 920, growth: 27.4, color: "#39a7a0" },
  { name: "Latin America", short: "LatAm", revenue: 560, growth: 21.1, color: "#e4a55b" },
];

export const products = [
  { name: "Cloud Modular Sofa", category: "Living room", revenue: 684200, units: 412, change: 24.8, margin: 31.4 },
  { name: "Arc Floor Lamp", category: "Lighting", revenue: 428600, units: 1284, change: 18.2, margin: 42.8 },
  { name: "Oslo Dining Table", category: "Dining", revenue: 386400, units: 308, change: 12.6, margin: 28.1 },
  { name: "Cove Lounge Chair", category: "Living room", revenue: 314800, units: 627, change: 9.4, margin: 35.2 },
];

export const datasets = [
  { name: "FY25_Sales_Transactions.xlsx", type: "XLSX", size: "2.4 MB", rows: "24,831", updated: "Today, 9:42 AM", status: "Analyzed", quality: "96.8%" },
  { name: "Operating_Expenses_Q4.csv", type: "CSV", size: "684 KB", rows: "3,204", updated: "Dec 4, 2025", status: "Analyzed", quality: "99.1%" },
  { name: "Product_Catalog_Master.xlsx", type: "XLSX", size: "1.1 MB", rows: "1,248", updated: "Dec 2, 2025", status: "Analyzed", quality: "98.4%" },
];

export const transactions = [
  { id: "LL-104892", date: "Dec 28, 2025", product: "Cloud Modular Sofa", region: "North America", channel: "Direct web", revenue: 4290, status: "Complete" },
  { id: "LL-104891", date: "Dec 28, 2025", product: "Arc Floor Lamp", region: "EMEA", channel: "Retail partner", revenue: 1290, status: "Complete" },
  { id: "LL-104890", date: "Dec 27, 2025", product: "Oslo Dining Table", region: "North America", channel: "Direct web", revenue: 2490, status: "Complete" },
  { id: "LL-104889", date: "Dec 27, 2025", product: "Cove Lounge Chair", region: "APAC", channel: "Marketplace", revenue: 890, status: "Refunded" },
  { id: "LL-104888", date: "Dec 26, 2025", product: "Cloud Modular Sofa", region: "Latin America", channel: "Retail partner", revenue: 3890, status: "Complete" },
  { id: "LL-104887", date: "Dec 26, 2025", product: "Arc Floor Lamp", region: "North America", channel: "Direct web", revenue: 1190, status: "Complete" },
  { id: "LL-104886", date: "Dec 25, 2025", product: "Oslo Dining Table", region: "EMEA", channel: "Retail partner", revenue: 2390, status: "Complete" },
  { id: "LL-104885", date: "Dec 24, 2025", product: "Cove Lounge Chair", region: "North America", channel: "Direct web", revenue: 840, status: "Complete" },
];

export const qualityColumns = [
  { name: "order_id", type: "Text", missing: 0, duplicates: 0, outliers: 0, quality: 100 },
  { name: "order_date", type: "Date", missing: 3, duplicates: 0, outliers: 0, quality: 99.9 },
  { name: "product_name", type: "Category", missing: 0, duplicates: 0, outliers: 0, quality: 100 },
  { name: "region", type: "Category", missing: 0, duplicates: 0, outliers: 0, quality: 100 },
  { name: "unit_price", type: "Currency", missing: 0, duplicates: 0, outliers: 2, quality: 99.6 },
  { name: "quantity", type: "Integer", missing: 8, duplicates: 0, outliers: 6, quality: 99.2 },
  { name: "discount_pct", type: "Percentage", missing: 42, duplicates: 0, outliers: 4, quality: 98.3 },
  { name: "customer_id", type: "Text", missing: 0, duplicates: 12, outliers: 0, quality: 99.7 },
];

export const insights = [
  {
    id: "ins-1", kind: "Opportunity", impact: "High", title: "APAC is your fastest-growing region, but underinvested",
    description: "APAC revenue grew 27.4% year over year—9 points ahead of the company average—yet represents just 19% of sales.",
    evidence: "Revenue $920K · Growth +27.4% · Share 19.1%", confidence: "High confidence", icon: "trend",
    action: "Model a 10% increase in regional inventory and localized campaign spend.",
  },
  {
    id: "ins-2", kind: "Weakness", impact: "Medium", title: "EMEA growth is trailing the rest of the portfolio",
    description: "At 9.2% growth, EMEA is 9.4 points below Luma Living's 18.6% overall growth rate.",
    evidence: "Revenue $1.24M · Growth +9.2% · Portfolio +18.6%", confidence: "High confidence", icon: "alert",
    action: "Compare channel mix and product availability against North America before changing spend.",
  },
  {
    id: "ins-3", kind: "Opportunity", impact: "Medium", title: "Cloud Modular Sofa leads revenue and is accelerating",
    description: "The Cloud Modular Sofa generated $684K this quarter with 31.4% gross margin and 24.8% growth.",
    evidence: "$684K revenue · 412 units · 31.4% gross margin", confidence: "High confidence", icon: "spark",
    action: "Test complementary product bundles to lift average order value.",
  },
  {
    id: "ins-4", kind: "Watchlist", impact: "Low", title: "Discount data is incomplete for 42 orders",
    description: "Missing discount values affect 0.17% of sales rows; this may understate promotional impact in channel analysis.",
    evidence: "42 missing values · 24,831 total rows · 98.3% field completeness", confidence: "Needs review", icon: "data",
    action: "Confirm whether blanks mean no discount or an unrecorded promotion.",
  },
];