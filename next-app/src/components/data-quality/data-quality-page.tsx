"use client";

import { useMemo, useState } from "react";
import { Activity, AlertTriangle, CalendarDays, ChevronDown, CopyCheck, Database, Gauge, Info, RefreshCw, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CleaningPreviewPanel } from "@/components/data-quality/cleaning-preview-panel";
import { ColumnQualityTable, QualityRecommendations } from "@/components/data-quality/quality-analysis";
import { DuplicateRecordsChart, MissingValuesChart, OutlierDistributionChart, QualityScoreChart } from "@/components/data-quality/quality-charts";
import { sampleDatasets } from "@/lib/dataset-data";
import { getMissingTotal, getOutlierTotal, getQualityProfile } from "@/lib/data-quality-data";

interface MetricCardProps {
  label: string;
  value: string;
  detail: string;
  icon: typeof Gauge;
  accent: string;
}

export function DataQualityPage() {
  const [selectedDatasetId, setSelectedDatasetId] = useState("sales-2026");
  const [analysisDate, setAnalysisDate] = useState("2026-12-06");
  const [runCount, setRunCount] = useState(0);
  const [runNotice, setRunNotice] = useState("");
  const profile = useMemo(() => getQualityProfile(selectedDatasetId), [selectedDatasetId]);
  const missingValues = getMissingTotal(profile);
  const outlierCount = getOutlierTotal(profile);
  const cellCount = profile.analyzedRecords * profile.columns.length;
  const missingPercent = cellCount === 0 ? 0 : (missingValues / cellCount) * 100;

  function runDemoCheck() {
    const nextRunCount = runCount + 1;
    setRunCount(nextRunCount);
    setRunNotice(`Demonstration check ${nextRunCount} complete for ${profile.datasetName} on ${analysisDate}. Sample metrics were refreshed locally; no source file was scanned.`);
  }

  return (
    <div className="mx-auto w-full max-w-[1440px] space-y-5">
      <section className="flex flex-col justify-between gap-4 xl:flex-row xl:items-end">
        <div>
          <div className="mb-2 flex items-center gap-2 text-[10px] font-semibold tracking-[0.13em] text-slate-400 uppercase"><ShieldCheck aria-hidden="true" className="size-3.5 text-[#526de5]" />Data governance</div>
          <h2 className="text-[25px] font-semibold tracking-[-0.045em] text-[#17233d] sm:text-[28px]">Data Quality</h2>
          <p className="mt-1.5 text-[12px] text-slate-500">Understand, monitor and improve the quality of your business data.</p>
        </div>

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-[minmax(205px,1.2fr)_minmax(160px,0.9fr)_auto] xl:min-w-[620px]">
          <label className="block"><span className="mb-1.5 block text-[9px] font-semibold tracking-[0.08em] text-slate-400 uppercase">Dataset</span><span className="relative block"><Database aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-3.5 -translate-y-1/2 text-slate-400" /><select aria-label="Select a dataset" value={selectedDatasetId} onChange={(event) => { setSelectedDatasetId(event.currentTarget.value); setRunNotice(""); }} className="h-10 w-full appearance-none rounded-lg border border-slate-200 bg-white pr-8 pl-9 text-[11px] font-medium text-slate-700 outline-none transition focus:border-[#a5b0ee] focus:ring-2 focus:ring-[#eef1ff]">{sampleDatasets.map((dataset) => <option key={dataset.id} value={dataset.id}>{dataset.name}</option>)}</select><ChevronDown aria-hidden="true" className="pointer-events-none absolute top-1/2 right-3 size-3.5 -translate-y-1/2 text-slate-400" /></span></label>
          <label className="block"><span className="mb-1.5 block text-[9px] font-semibold tracking-[0.08em] text-slate-400 uppercase">Analysis date</span><span className="relative block"><CalendarDays aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-3.5 -translate-y-1/2 text-slate-400" /><input aria-label="Analysis date" type="date" value={analysisDate} onChange={(event) => { setAnalysisDate(event.currentTarget.value); setRunNotice(""); }} className="h-10 w-full rounded-lg border border-slate-200 bg-white pr-2 pl-9 text-[11px] text-slate-700 outline-none transition focus:border-[#a5b0ee] focus:ring-2 focus:ring-[#eef1ff]" /></span></label>
          <div className="flex items-end"><Button type="button" onClick={runDemoCheck} className="h-10 w-full bg-[#526de5] px-4 text-[11px] shadow-[0_2px_5px_rgba(82,109,229,0.16)] hover:bg-[#425bd1] sm:w-auto"><RefreshCw aria-hidden="true" className="size-3.5" />Run Quality Check</Button></div>
        </div>
      </section>

      <div className="flex flex-col gap-2 rounded-xl border border-[#e0e6fb] bg-[#f7f8ff] px-3.5 py-3 sm:flex-row sm:items-center sm:justify-between sm:px-4">
        <div className="flex items-start gap-2.5"><Info aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-[#526de5]" /><p className="text-[10px] leading-4 text-slate-600"><strong className="font-semibold text-slate-700">Demonstration data.</strong> Quality scores, record counts, charts and suggestions are illustrative mock values for <strong className="font-semibold text-slate-700">{profile.datasetName}</strong>; no live dataset has been analyzed.</p></div>
        <span className="w-fit shrink-0 rounded-full border border-[#dfe5fb] bg-white px-2.5 py-1 text-[9px] font-medium text-[#526de5]">Sample analysis</span>
      </div>

      {runNotice && <div role="status" aria-live="polite" className="flex items-start gap-2 rounded-lg border border-emerald-100 bg-emerald-50/80 px-3 py-2.5 text-[10px] leading-4 text-emerald-800"><ShieldCheck aria-hidden="true" className="mt-0.5 size-3.5 shrink-0" />{runNotice}</div>}

      <section aria-label="Dataset health overview" className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Overall Data Quality Score" value={`${profile.overallScore}/100`} detail="Composite demonstration score" icon={Gauge} accent="blue" />
        <MetricCard label="Missing Values" value={missingValues.toLocaleString("en-US")} detail={`${missingPercent.toFixed(2)}% of assessed cells`} icon={AlertTriangle} accent="amber" />
        <MetricCard label="Duplicate Records" value={profile.duplicateRecords.toLocaleString("en-US")} detail={`${profile.duplicateGroups} possible duplicate groups`} icon={CopyCheck} accent="violet" />
        <MetricCard label="Outlier Count" value={outlierCount.toLocaleString("en-US")} detail="Potential numeric anomalies" icon={Activity} accent="rose" />
      </section>

      <section aria-label="Data quality visualizations" className="grid grid-cols-1 gap-3 xl:grid-cols-2">
        <QualityScoreChart profile={profile} />
        <MissingValuesChart profile={profile} />
        <DuplicateRecordsChart profile={profile} />
        <OutlierDistributionChart profile={profile} />
      </section>

      <ColumnQualityTable profile={profile} />
      <QualityRecommendations profile={profile} />
      <CleaningPreviewPanel key={profile.datasetId} profile={profile} />

      <p className="flex items-start gap-2 px-1 pb-1 text-[9px] leading-4 text-slate-400"><Info aria-hidden="true" className="mt-0.5 size-3 shrink-0" />Demonstration mode: this page does not read, modify or persist dataset files. Cleaning previews are illustrative proposals only.</p>
    </div>
  );
}

function MetricCard({ label, value, detail, icon: Icon, accent }: MetricCardProps) {
  const accentStyles: Record<string, { icon: string; marker: string }> = {
    blue: { icon: "bg-[#eef1ff] text-[#526de5]", marker: "bg-[#526de5]" },
    amber: { icon: "bg-amber-50 text-amber-600", marker: "bg-amber-400" },
    violet: { icon: "bg-violet-50 text-violet-600", marker: "bg-violet-500" },
    rose: { icon: "bg-rose-50 text-rose-600", marker: "bg-rose-500" },
  };
  const styles = accentStyles[accent] ?? accentStyles.blue;
  return <Card className="border-slate-200/80 p-4 shadow-[0_2px_9px_rgba(24,39,75,0.03)] transition-shadow hover:shadow-[0_5px_18px_rgba(24,39,75,0.055)] sm:p-4.5">
    <div className="flex items-start justify-between gap-3"><div className="min-w-0"><p className="text-[10px] font-medium text-slate-500">{label}</p><p className="mt-2 text-[23px] font-semibold tabular-nums tracking-[-0.045em] text-[#17233d]">{value}</p><p className="mt-1 text-[9px] text-slate-400">{detail}</p></div><span className={`grid size-9 shrink-0 place-items-center rounded-xl ${styles.icon}`}><Icon aria-hidden="true" className="size-4" /></span></div>
    <div className="mt-3 flex items-center gap-1.5 border-t border-slate-100 pt-2.5 text-[9px] text-slate-400"><span className={`size-1.5 rounded-full ${styles.marker}`} />Demonstration metric</div>
  </Card>;
}
