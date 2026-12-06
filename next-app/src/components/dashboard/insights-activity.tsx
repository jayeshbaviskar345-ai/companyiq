import Link from "next/link";
import { ArrowRight, ArrowUpRight, CircleAlert, Database, FileText, Sparkles, TriangleAlert } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { businessInsights, recentActivity, type InsightCategory } from "@/lib/dashboard-data";

const insightAppearance: Record<InsightCategory, { icon: typeof Sparkles; className: string; metricClass: string }> = {
  Opportunity: { icon: ArrowUpRight, className: "bg-blue-50 text-blue-700", metricClass: "text-blue-700" },
  "Product health": { icon: CircleAlert, className: "bg-violet-50 text-violet-700", metricClass: "text-violet-700" },
  "Cost watch": { icon: TriangleAlert, className: "bg-amber-50 text-amber-700", metricClass: "text-amber-700" },
};

export function SampleInsightsPanel() {
  return <Card className="h-full border-slate-200/80 shadow-[0_1px_2px_rgba(16,24,40,0.03)]">
    <CardContent className="p-5 sm:p-6">
      <div className="mb-4 flex items-start justify-between gap-3"><div><div className="flex items-center gap-1.5"><Sparkles className="size-3.5 text-[#8972e8]" /><h2 className="text-[13px] font-semibold tracking-[-0.01em] text-[#17233d]">Business signals</h2></div><p className="mt-1 text-[10px] text-slate-400">A starting point for your next review</p></div><Link href="/ai-insights" className="inline-flex items-center gap-1 text-[10px] font-medium text-[#526de5] transition hover:text-[#344cb8]">View all<ArrowRight className="size-3" /></Link></div>
      <div className="mb-3 flex items-center gap-2 rounded-lg border border-violet-100 bg-violet-50/70 px-3 py-2"><span className="grid size-5 place-items-center rounded-md bg-white text-[#8972e8]"><Sparkles className="size-3" /></span><p className="text-[9px] leading-4 text-violet-800"><strong className="font-semibold">Sample insights</strong><span className="text-violet-700"> · illustrative only, not actual AI analysis</span></p></div>
      <div className="divide-y divide-slate-100">
        {businessInsights.map((insight) => { const appearance = insightAppearance[insight.category]; const Icon = appearance.icon; return <article key={insight.id} className="flex gap-3 py-3 first:pt-1 last:pb-0">
          <span className={`mt-0.5 grid size-7 shrink-0 place-items-center rounded-lg ${appearance.className}`}><Icon className="size-3.5" /></span>
          <div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-x-2 gap-y-1"><span className="text-[9px] font-semibold tracking-wide text-slate-400 uppercase">{insight.category}</span><span className={`text-[10px] font-semibold ${appearance.metricClass}`}>{insight.metric}</span><span className="text-[9px] text-slate-400">{insight.metricLabel}</span></div><h3 className="mt-1 text-[11px] font-semibold text-slate-700">{insight.title}</h3><p className="mt-1 text-[10px] leading-[1.55] text-slate-500">{insight.description}</p></div>
        </article>; })}
      </div>
    </CardContent>
  </Card>;
}

export function RecentActivityPanel() {
  return <Card className="h-full border-slate-200/80 shadow-[0_1px_2px_rgba(16,24,40,0.03)]">
    <CardContent className="p-5 sm:p-6">
      <div className="mb-4 flex items-start justify-between gap-3"><div><h2 className="text-[13px] font-semibold tracking-[-0.01em] text-[#17233d]">Recent activity</h2><p className="mt-1 text-[10px] text-slate-400">Latest changes in your workspace</p></div><Link href="/data-sources" className="text-[10px] font-medium text-[#526de5] transition hover:text-[#344cb8]">View activity</Link></div>
      <div className="space-y-1">
        {recentActivity.map((activity) => { const Icon = activity.kind === "dataset" ? Database : FileText; return <div key={activity.id} className="flex items-start gap-3 rounded-lg px-2 py-3 transition hover:bg-slate-50">
          <span className={`mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg ${activity.kind === "dataset" ? "bg-[#eef1ff] text-[#526de5]" : "bg-[#edf6f4] text-[#31877b]"}`}><Icon className="size-3.5" /></span>
          <div className="min-w-0 flex-1"><p className="truncate text-[11px] font-semibold text-slate-700">{activity.title}</p><p className="mt-0.5 text-[9px] text-slate-400">{activity.detail}</p></div><time className="shrink-0 pt-0.5 text-[9px] text-slate-400">{activity.time}</time>
        </div>; })}
      </div>
      <div className="mt-2 flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2.5"><span className="size-1.5 rounded-full bg-emerald-500" /><p className="text-[9px] text-slate-500">All connected datasets are up to date</p></div>
    </CardContent>
  </Card>;
}
