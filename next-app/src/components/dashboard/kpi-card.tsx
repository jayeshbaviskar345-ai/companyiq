import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import type { KpiMetric } from "@/lib/dashboard-data";
import { Card, CardContent } from "@/components/ui/card";

export function KpiCard({ metric }: { metric: KpiMetric }) {
  const positive = metric.direction === "up";
  const points = metric.trend.map((value, index) => `${index * 10},${56 - value}`).join(" ");

  return (
    <Card className="group overflow-hidden border-slate-200/80 bg-white shadow-[0_1px_2px_rgba(16,24,40,0.03)] transition duration-200 hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-[0_10px_26px_rgba(16,24,40,0.06)]">
      <CardContent className="p-5 sm:p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-[12px] font-medium text-slate-500">{metric.label}</p>
            <p className="mt-2.5 text-[25px] font-semibold leading-none tracking-[-0.045em] text-[#17233d]">{metric.value}</p>
          </div>
          <svg aria-label={`${metric.label} recent trend`} role="img" viewBox="0 0 90 56" className="mt-2 h-11 w-[72px] overflow-visible">
            <polyline points={points} fill="none" stroke={metric.accent} strokeWidth="2.25" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
            <circle cx="90" cy={56 - (metric.trend.at(-1) ?? 0)} r="2.6" fill={metric.accent} />
          </svg>
        </div>
        <div className="mt-4 flex items-center gap-2">
          <span className={`inline-flex items-center gap-0.5 rounded-md px-1.5 py-1 text-[10px] font-semibold ${positive ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>
            {positive ? <ArrowUpRight className="size-3" /> : <ArrowDownRight className="size-3" />}
            {metric.change}
          </span>
          <span className="text-[10px] text-slate-400">{metric.comparison}</span>
        </div>
      </CardContent>
    </Card>
  );
}
