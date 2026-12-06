import { Activity, AlertTriangle, CalendarDays, CheckCircle2, CopyCheck, type LucideIcon } from "lucide-react";
import { Card } from "@/components/ui/card";
import { type ColumnQualityMetric, type DataQualityProfile, type QualityRecommendationKind, type QualityStatus } from "@/lib/data-quality-data";

const statusStyles: Record<QualityStatus, string> = {
  Healthy: "border-emerald-100 bg-emerald-50 text-emerald-700",
  Warning: "border-amber-100 bg-amber-50 text-amber-700",
  Critical: "border-rose-100 bg-rose-50 text-rose-700",
};

const recommendationDetails: Record<QualityRecommendationKind, { label: string; icon: LucideIcon; style: string }> = {
  missing: { label: "Missing values", icon: AlertTriangle, style: "bg-amber-50 text-amber-700" },
  duplicates: { label: "Duplicates", icon: CopyCheck, style: "bg-violet-50 text-violet-700" },
  outliers: { label: "Outliers", icon: Activity, style: "bg-rose-50 text-rose-700" },
  formats: { label: "Formatting", icon: CalendarDays, style: "bg-sky-50 text-sky-700" },
};

export function ColumnQualityTable({ profile }: { profile: DataQualityProfile }) {
  return <Card className="overflow-hidden border-slate-200/80 shadow-[0_2px_10px_rgba(24,39,75,0.035)]">
    <div className="flex flex-col justify-between gap-1 border-b border-slate-100 px-4 py-4 sm:flex-row sm:items-center sm:px-5">
      <div><h3 className="text-[13px] font-semibold text-[#17233d]">Column-level quality</h3><p className="mt-1 text-[10px] text-slate-500">Completeness, uniqueness and anomaly signals for each field.</p></div>
      <span className="text-[10px] text-slate-400">{profile.columns.length} columns <span className="mx-1">·</span> {profile.analyzedRecords.toLocaleString("en-US")} records each</span>
    </div>
    <div className="overflow-x-auto">
      <table className="w-full min-w-[940px] border-collapse text-left">
        <thead><tr className="border-b border-slate-100 bg-slate-50/70 text-[9px] font-semibold text-slate-500">
          <th scope="col" className="px-4 py-3 sm:px-5">Column name</th>
          <th scope="col" className="px-3 py-3">Data type</th>
          <th scope="col" className="px-3 py-3 text-right">Total records</th>
          <th scope="col" className="px-3 py-3 text-right">Missing values</th>
          <th scope="col" className="px-3 py-3 text-right">Missing %</th>
          <th scope="col" className="px-3 py-3 text-right">Unique values</th>
          <th scope="col" className="px-3 py-3 text-right">Outliers</th>
          <th scope="col" className="px-4 py-3">Quality status</th>
        </tr></thead>
        <tbody className="divide-y divide-slate-100">{profile.columns.map((column) => <ColumnRow key={column.name} column={column} />)}</tbody>
      </table>
    </div>
    <div className="flex flex-wrap items-center gap-4 border-t border-slate-100 bg-slate-50/50 px-4 py-3 text-[9px] text-slate-500 sm:px-5">
      <span className="font-medium text-slate-600">Status guide</span>
      {(["Healthy", "Warning", "Critical"] as const).map((status) => <span key={status} className="inline-flex items-center gap-1.5"><span className={`size-1.5 rounded-full ${status === "Healthy" ? "bg-emerald-500" : status === "Warning" ? "bg-amber-500" : "bg-rose-500"}`} />{status}</span>)}
    </div>
  </Card>;
}

function ColumnRow({ column }: { column: ColumnQualityMetric }) {
  const missingPercent = (column.missingValues / column.totalRecords) * 100;
  return <tr className="transition-colors hover:bg-[#fafbff]">
    <td className="px-4 py-3 text-[11px] font-semibold text-slate-800 sm:px-5">{column.name}</td>
    <td className="px-3 py-3"><span className="whitespace-nowrap rounded-md border border-slate-200 bg-white px-2 py-1 text-[9px] text-slate-500">{column.dataType}</span></td>
    <td className="px-3 py-3 text-right text-[10px] tabular-nums text-slate-600">{column.totalRecords.toLocaleString("en-US")}</td>
    <td className="px-3 py-3 text-right text-[10px] tabular-nums text-slate-600">{column.missingValues.toLocaleString("en-US")}</td>
    <td className="px-3 py-3 text-right text-[10px] tabular-nums text-slate-600">{missingPercent.toFixed(2)}%</td>
    <td className="px-3 py-3 text-right text-[10px] tabular-nums text-slate-600">{column.uniqueValues.toLocaleString("en-US")}</td>
    <td className="px-3 py-3 text-right text-[10px] tabular-nums text-slate-600">{column.outlierCount.toLocaleString("en-US")}</td>
    <td className="px-4 py-3"><span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-1 text-[9px] font-medium ${statusStyles[column.status]}`}>{column.status === "Healthy" ? <CheckCircle2 aria-hidden="true" className="size-3" /> : <span className={`size-1.5 rounded-full ${column.status === "Critical" ? "bg-rose-500" : "bg-amber-500"}`} />}{column.status}</span></td>
  </tr>;
}

export function QualityRecommendations({ profile }: { profile: DataQualityProfile }) {
  const openIssueCount = profile.recommendations.length;
  return <section aria-labelledby="recommendations-title" className="space-y-3">
    <div className="flex flex-col justify-between gap-1 sm:flex-row sm:items-end"><div><h3 id="recommendations-title" className="text-[13px] font-semibold text-[#17233d]">Recommended actions</h3><p className="mt-1 text-[10px] text-slate-500">Review suggested next steps before changing source data.</p></div><span className="w-fit rounded-full border border-amber-100 bg-amber-50 px-2.5 py-1 text-[9px] font-medium text-amber-700">{openIssueCount} suggestions · demo</span></div>
    <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
      {profile.recommendations.map((recommendation) => {
        const detail = recommendationDetails[recommendation.kind];
        const Icon = detail.icon;
        return <Card key={recommendation.id} className="border-slate-200/80 p-4 shadow-[0_2px_9px_rgba(24,39,75,0.025)] transition-colors hover:border-slate-300 sm:p-4.5">
          <div className="flex items-start gap-3">
            <span className={`mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg ${detail.style}`}><Icon aria-hidden="true" className="size-4" /></span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2"><span className={`rounded-md px-2 py-1 text-[9px] font-medium ${detail.style}`}>{detail.label}</span><span className="text-[9px] text-slate-400">{recommendation.affectedRecords.toLocaleString("en-US")} affected records</span></div>
              <p className="mt-2 text-[11px] font-medium leading-4 text-slate-800">{recommendation.description}</p>
              <div className="mt-2 flex flex-wrap items-start gap-x-4 gap-y-1.5 text-[9px]"><span className="text-slate-500">Column <strong className="ml-1 font-semibold text-slate-700">{recommendation.affectedColumn}</strong></span><span className="min-w-0 flex-1 text-slate-500">Suggested action <strong className="ml-1 font-medium leading-4 text-slate-700">{recommendation.suggestedAction}</strong></span></div>
            </div>
          </div>
        </Card>;
      })}
    </div>
  </section>;
}
