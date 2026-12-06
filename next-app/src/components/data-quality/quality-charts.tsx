"use client";

import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, AlertTriangle, CopyCheck, ShieldCheck } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { getMissingTotal, getOutlierTotal, type DataQualityProfile } from "@/lib/data-quality-data";

const chartColors = { blue: "#526de5", violet: "#8972e8", teal: "#35a59a", grid: "#edf0f5", axis: "#8792a7" };

function useChartsReady() {
  const [ready, setReady] = useState(false);
  useEffect(() => setReady(true), []);
  return ready;
}

function Heading({ icon: Icon, title, subtitle, trailing }: { icon: typeof ShieldCheck; title: string; subtitle: string; trailing?: string }) {
  return <div className="mb-3 flex items-start justify-between gap-3">
    <div className="flex min-w-0 items-start gap-2.5"><span className="mt-0.5 grid size-7 shrink-0 place-items-center rounded-lg bg-[#f0f2ff] text-[#526de5]"><Icon aria-hidden="true" className="size-3.5" /></span><div><h3 className="text-[12px] font-semibold text-[#17233d]">{title}</h3><p className="mt-1 text-[10px] text-slate-400">{subtitle}</p></div></div>
    {trailing && <span className="shrink-0 text-[9px] text-slate-400">{trailing}</span>}
  </div>;
}

export function QualityScoreChart({ profile }: { profile: DataQualityProfile }) {
  const chartsReady = useChartsReady();
  const data = [{ name: "Quality score", value: profile.overallScore }, { name: "Remaining", value: 100 - profile.overallScore }];
  const scoreColor = profile.overallScore >= 90 ? "#35a59a" : profile.overallScore >= 80 ? chartColors.blue : "#e99b48";

  return <Card className="h-full border-slate-200/80 shadow-[0_2px_10px_rgba(24,39,75,0.035)]">
    <CardContent className="p-4 sm:p-5">
      <Heading icon={ShieldCheck} title="Overall quality score" subtitle="Composite score across data checks" trailing="Demo" />
      <div className="flex min-h-[205px] items-center justify-center gap-5 sm:gap-8">
        <div className="relative size-[164px] shrink-0" role="img" aria-label={`Demonstration data quality score ${profile.overallScore} out of 100`}>
          <ResponsiveContainer width="100%" height="100%" initialDimension={chartsReady ? { width: 164, height: 164 } : undefined}>
            <PieChart>
              <Pie data={data} dataKey="value" nameKey="name" startAngle={90} endAngle={-270} innerRadius={58} outerRadius={74} stroke="none" paddingAngle={1}>
                <Cell fill={scoreColor} /><Cell fill="#edf0f7" />
              </Pie>
              <Tooltip formatter={(value) => [`${value}/100`, "Score"]} contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 9, fontSize: 10 }} />
            </PieChart>
          </ResponsiveContainer>
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center"><span className="text-[30px] font-semibold tracking-[-0.06em] text-[#17233d]">{profile.overallScore}</span><span className="mt-0.5 text-[9px] font-medium text-slate-400">out of 100</span></div>
        </div>
        <div className="min-w-0 space-y-3">
          <div><p className="text-xs font-semibold text-slate-800">{profile.overallScore >= 90 ? "Strong data health" : profile.overallScore >= 80 ? "Good foundation" : "Review recommended"}</p><p className="mt-1 max-w-[160px] text-[10px] leading-4 text-slate-500">Calculated from completeness, uniqueness, valid formats and outlier checks.</p></div>
          <div className="space-y-1.5 border-t border-slate-100 pt-2.5 text-[10px]"><div className="flex items-center justify-between gap-3"><span className="text-slate-500">Columns assessed</span><strong className="tabular-nums text-slate-700">{profile.columns.length}</strong></div><div className="flex items-center justify-between gap-3"><span className="text-slate-500">Rows assessed</span><strong className="tabular-nums text-slate-700">{profile.analyzedRecords.toLocaleString("en-US")}</strong></div></div>
        </div>
      </div>
    </CardContent>
  </Card>;
}

export function MissingValuesChart({ profile }: { profile: DataQualityProfile }) {
  const chartsReady = useChartsReady();
  const data = profile.columns.map((column) => ({ column: column.name, missing: column.missingValues })).sort((a, b) => b.missing - a.missing);
  const totalMissing = getMissingTotal(profile);
  return <Card className="h-full border-slate-200/80 shadow-[0_2px_10px_rgba(24,39,75,0.035)]">
    <CardContent className="p-4 sm:p-5">
      <Heading icon={Activity} title="Missing values by column" subtitle="Count of blank or null cells" trailing={`${totalMissing.toLocaleString("en-US")} total`} />
      <div className="h-[208px] w-full" role="img" aria-label="Demonstration bar chart showing missing values for each dataset column">
        <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={chartsReady ? { width: 460, height: 208 } : undefined}>
          <BarChart data={data} layout="vertical" margin={{ top: 3, right: 16, left: 5, bottom: 2 }}>
            <CartesianGrid stroke={chartColors.grid} horizontal={false} />
            <XAxis type="number" axisLine={false} tickLine={false} tick={{ fill: chartColors.axis, fontSize: 9 }} allowDecimals={false} />
            <YAxis type="category" dataKey="column" width={96} axisLine={false} tickLine={false} tick={{ fill: "#647086", fontSize: 9 }} />
            <Tooltip cursor={{ fill: "#f7f8fb" }} contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 9, fontSize: 10 }} formatter={(value) => [Number(value).toLocaleString("en-US"), "Missing"]} />
            <Bar dataKey="missing" name="Missing" fill={chartColors.blue} radius={[0, 4, 4, 0]} maxBarSize={16} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </CardContent>
  </Card>;
}

export function DuplicateRecordsChart({ profile }: { profile: DataQualityProfile }) {
  const chartsReady = useChartsReady();
  const duplicatePercent = (profile.duplicateRecords / profile.analyzedRecords) * 100;
  const data = [{ name: "Records", unique: profile.analyzedRecords - profile.duplicateRecords, duplicates: profile.duplicateRecords }];
  return <Card className="h-full border-slate-200/80 shadow-[0_2px_10px_rgba(24,39,75,0.035)]">
    <CardContent className="p-4 sm:p-5">
      <Heading icon={CopyCheck} title="Duplicate records" subtitle="Potential repeated row identifiers" trailing={`${profile.duplicateGroups} groups`} />
      <div className="mt-5 grid grid-cols-2 gap-2.5">
        <div className="rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-3"><p className="text-[10px] text-slate-500">Potential duplicates</p><p className="mt-1 text-xl font-semibold tabular-nums tracking-[-0.04em] text-[#17233d]">{profile.duplicateRecords.toLocaleString("en-US")}</p></div>
        <div className="rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-3"><p className="text-[10px] text-slate-500">Share of records</p><p className="mt-1 text-xl font-semibold tabular-nums tracking-[-0.04em] text-[#17233d]">{duplicatePercent.toFixed(1)}%</p></div>
      </div>
      <div className="mt-4 h-[86px] w-full" role="img" aria-label={`Demonstration duplicate records summary: ${profile.duplicateRecords} possible duplicate rows out of ${profile.analyzedRecords} total`}>
        <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={chartsReady ? { width: 430, height: 86 } : undefined}>
          <BarChart data={data} layout="vertical" margin={{ top: 4, right: 2, left: 0, bottom: 2 }}>
            <XAxis type="number" hide domain={[0, profile.analyzedRecords]} />
            <YAxis type="category" dataKey="name" hide />
            <Tooltip contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 9, fontSize: 10 }} formatter={(value, name) => [Number(value).toLocaleString("en-US"), name === "unique" ? "Unique rows" : "Potential duplicates"]} />
            <Bar dataKey="unique" stackId="records" fill="#dfe4f2" radius={[4, 0, 0, 4]} />
            <Bar dataKey="duplicates" stackId="records" fill="#8972e8" radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-2 border-t border-slate-100 pt-3 text-[9px] text-slate-500"><span className="inline-flex items-center gap-1.5"><i className="size-2 rounded-sm bg-[#dfe4f2]" />Unique rows {(profile.analyzedRecords - profile.duplicateRecords).toLocaleString("en-US")}</span><span className="inline-flex items-center gap-1.5"><i className="size-2 rounded-sm bg-[#8972e8]" />Potential duplicates {profile.duplicateRecords.toLocaleString("en-US")}</span></div>
    </CardContent>
  </Card>;
}

export function OutlierDistributionChart({ profile }: { profile: DataQualityProfile }) {
  const chartsReady = useChartsReady();
  const data = profile.columns.filter((column) => column.outlierCount > 0).map((column) => ({ column: column.name, outliers: column.outlierCount })).sort((a, b) => b.outliers - a.outliers);
  const total = getOutlierTotal(profile);
  return <Card className="h-full border-slate-200/80 shadow-[0_2px_10px_rgba(24,39,75,0.035)]">
    <CardContent className="p-4 sm:p-5">
      <Heading icon={AlertTriangle} title="Outlier distribution" subtitle="Flagged numerical values by column" trailing={`${total.toLocaleString("en-US")} total`} />
      {data.length === 0 ? <div className="grid h-[208px] place-items-center text-xs text-slate-400">No sample outliers in this dataset.</div> : <div className="h-[208px] w-full" role="img" aria-label="Demonstration chart showing the distribution of outliers across numerical columns">
        <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={chartsReady ? { width: 460, height: 208 } : undefined}>
          <BarChart data={data} layout="vertical" margin={{ top: 3, right: 16, left: 5, bottom: 2 }}>
            <CartesianGrid stroke={chartColors.grid} horizontal={false} />
            <XAxis type="number" axisLine={false} tickLine={false} tick={{ fill: chartColors.axis, fontSize: 9 }} allowDecimals={false} />
            <YAxis type="category" dataKey="column" width={96} axisLine={false} tickLine={false} tick={{ fill: "#647086", fontSize: 9 }} />
            <Tooltip cursor={{ fill: "#f7f8fb" }} contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 9, fontSize: 10 }} formatter={(value) => [Number(value).toLocaleString("en-US"), "Potential outliers"]} />
            <Bar dataKey="outliers" name="Potential outliers" fill={chartColors.violet} radius={[0, 4, 4, 0]} maxBarSize={16} />
          </BarChart>
        </ResponsiveContainer>
      </div>}
    </CardContent>
  </Card>;
}
