import type { LucideIcon } from "lucide-react";
import {
  Activity,
  BarChart3,
  Database,
  FileBarChart2,
  Gauge,
  LayoutDashboard,
  MessageSquareText,
  Settings2,
  Sparkles,
} from "lucide-react";

export interface NavigationItem {
  label: string;
  href: string;
  icon: LucideIcon;
  description: string;
}

export const navigationItems: NavigationItem[] = [
  { label: "Overview", href: "/", icon: LayoutDashboard, description: "Business overview" },
  { label: "Data Sources", href: "/data-sources", icon: Database, description: "Datasets and uploads" },
  { label: "Data Quality", href: "/data-quality", icon: Gauge, description: "Data health checks" },
  { label: "Analytics", href: "/analytics", icon: BarChart3, description: "Explore performance" },
  { label: "AI Insights", href: "/ai-insights", icon: Sparkles, description: "Opportunities and risks" },
  { label: "AI Analyst", href: "/ai-analyst", icon: MessageSquareText, description: "Ask about your data" },
  { label: "Reports", href: "/reports", icon: FileBarChart2, description: "Executive reports" },
  { label: "Settings", href: "/settings", icon: Settings2, description: "Workspace preferences" },
];

export function getNavigationItem(pathname: string): NavigationItem | undefined {
  return navigationItems.find((item) => item.href === pathname || (item.href !== "/" && pathname.startsWith(`${item.href}/`)));
}
