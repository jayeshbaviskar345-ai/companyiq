"use client";

import { useState } from "react";
import { AlertTriangle, Check, ChevronDown, ClipboardCheck, FileCheck2, Info, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { getMissingTotal, getOutlierTotal, type DataQualityProfile } from "@/lib/data-quality-data";

type CleaningAction = "duplicates" | "missing" | "outliers" | "formats";

const actions: Array<{ value: CleaningAction; label: string; description: string }> = [
  { value: "duplicates", label: "Remove duplicate rows", description: "Review likely repeated identifiers and estimate distinct rows." },
  { value: "missing", label: "Handle missing values", description: "Choose a column and a treatment for blank cells." },
  { value: "outliers", label: "Detect outliers", description: "Flag values outside the sample distribution for review." },
  { value: "formats", label: "Standardize column formats", description: "Normalize values to a consistent display format." },
];

const strategies: Record<CleaningAction, string[]> = {
  duplicates: ["Keep newest record in each group", "Keep oldest record in each group"],
  missing: ["Leave missing and flag for review", "Fill with most frequent value"],
  outliers: ["Flag for review; keep raw value", "Cap at 95th percentile (preview only)"],
  formats: ["Normalize dates to YYYY-MM-DD", "Trim whitespace and standardize labels"],
};

interface ProposedChange {
  actionLabel: string;
  column: string;
  affectedRecords: number;
  strategy: string;
  expectedImpact: string;
}

function getStrategies(action: CleaningAction, column?: DataQualityProfile["columns"][number]) {
  if (action !== "missing") return strategies[action];
  const numeric = /integer|decimal|currency|percentage/i.test(column?.dataType ?? "");
  return ["Leave missing and flag for review", numeric ? "Fill with column median" : "Fill with most frequent value"];
}

function getActionColumns(profile: DataQualityProfile, action: CleaningAction) {
  if (action === "missing") return profile.columns.filter((item) => item.missingValues > 0);
  if (action === "outliers") return profile.columns.filter((item) => item.outlierCount > 0);
  if (action === "formats") {
    const names = new Set(profile.recommendations.filter((item) => item.kind === "formats").map((item) => item.affectedColumn));
    return profile.columns.filter((item) => names.has(item.name));
  }
  return [];
}

export function CleaningPreviewPanel({ profile }: { profile: DataQualityProfile }) {
  const [action, setAction] = useState<CleaningAction>("duplicates");
  const [columnName, setColumnName] = useState(profile.columns[0]?.name ?? "");
  const [strategy, setStrategy] = useState(strategies.duplicates[0]);
  const [preview, setPreview] = useState<ProposedChange | null>(null);

  const selectableColumns = getActionColumns(profile, action);
  const column = selectableColumns.find((item) => item.name === columnName) ?? selectableColumns[0];
  const usesColumn = action !== "duplicates";
  const actionStrategies = getStrategies(action, column);
  const currentStrategy = actionStrategies.includes(strategy) ? strategy : actionStrategies[0];

  function handleActionChange(value: CleaningAction) {
    const nextColumn = getActionColumns(profile, value)[0];
    setAction(value);
    setColumnName(nextColumn?.name ?? "");
    setStrategy(getStrategies(value, nextColumn)[0]);
    setPreview(null);
  }

  function handleColumnChange(value: string) {
    const nextColumn = selectableColumns.find((item) => item.name === value);
    setColumnName(value);
    setStrategy(getStrategies(action, nextColumn)[0]);
    setPreview(null);
  }

  function createPreview() {
    const targetColumn = column;
    const affectedRecords = action === "duplicates"
      ? profile.duplicateRecords
      : action === "missing"
        ? (targetColumn?.missingValues ?? getMissingTotal(profile))
          : action === "outliers"
          ? (targetColumn?.outlierCount ?? getOutlierTotal(profile))
          : profile.recommendations.find((item) => item.kind === "formats" && item.affectedColumn === targetColumn?.name)?.affectedRecords ?? 0;
    const selectedAction = actions.find((item) => item.value === action);
    let expectedImpact = "Source values stay unchanged; this preview only outlines the proposed review.";

    if (action === "duplicates") {
      expectedImpact = `Would review ${affectedRecords.toLocaleString("en-US")} repeated rows across ${profile.duplicateGroups} groups. Estimated distinct rows: ${(profile.analyzedRecords - affectedRecords).toLocaleString("en-US")}.`;
    } else if (action === "missing") {
      expectedImpact = `Would apply “${currentStrategy}” to ${affectedRecords.toLocaleString("en-US")} missing cell${affectedRecords === 1 ? "" : "s"} in ${targetColumn?.name ?? "selected columns"}.`;
    } else if (action === "outliers") {
      expectedImpact = `Would flag ${affectedRecords.toLocaleString("en-US")} potential outlier${affectedRecords === 1 ? "" : "s"} in ${targetColumn?.name ?? "selected columns"} for review.`;
    } else {
      expectedImpact = `Would standardize ${affectedRecords.toLocaleString("en-US")} values in ${targetColumn?.name ?? "selected columns"} using the selected format rule.`;
    }

    setPreview({
      actionLabel: selectedAction?.label ?? "Preview change",
      column: usesColumn ? (targetColumn?.name ?? "All columns") : "All duplicate groups",
      affectedRecords,
      strategy: currentStrategy,
      expectedImpact,
    });
  }

  return <Card className="overflow-hidden border-slate-200/80 shadow-[0_2px_10px_rgba(24,39,75,0.035)]">
    <div className="flex flex-col justify-between gap-2 border-b border-slate-100 bg-white px-4 py-4 sm:flex-row sm:items-center sm:px-5">
      <div className="flex items-start gap-3"><span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg bg-[#f0f2ff] text-[#526de5]"><Sparkles aria-hidden="true" className="size-4" /></span><div><h3 className="text-[13px] font-semibold text-[#17233d]">Cleaning preview</h3><p className="mt-1 text-[10px] text-slate-500">Explore a proposed change before deciding what to do.</p></div></div>
      <span className="w-fit rounded-full border border-violet-100 bg-violet-50 px-2.5 py-1 text-[9px] font-medium text-violet-700">Preview only</span>
    </div>

    <div className="grid gap-5 p-4 sm:p-5 lg:grid-cols-[minmax(0,1fr)_minmax(250px,0.9fr)]">
      <div className="space-y-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="block"><span className="mb-1.5 block text-[10px] font-medium text-slate-600">Cleaning action</span><span className="relative block"><select value={action} onChange={(event) => handleActionChange(event.currentTarget.value as CleaningAction)} className="h-10 w-full appearance-none rounded-lg border border-slate-200 bg-white px-3 pr-8 text-[11px] text-slate-700 outline-none transition focus:border-[#a5b0ee] focus:ring-2 focus:ring-[#eef1ff]">{actions.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</select><ChevronDown aria-hidden="true" className="pointer-events-none absolute top-1/2 right-3 size-3.5 -translate-y-1/2 text-slate-400" /></span><span className="mt-1.5 block text-[9px] leading-4 text-slate-400">{actions.find((item) => item.value === action)?.description}</span></label>
          <label className="block"><span className="mb-1.5 block text-[10px] font-medium text-slate-600">{usesColumn ? "Affected column" : "Record set"}</span><span className="relative block"><select value={usesColumn ? (column?.name ?? "") : "all"} onChange={(event) => handleColumnChange(event.currentTarget.value)} disabled={!usesColumn || selectableColumns.length === 0} className="h-10 w-full appearance-none rounded-lg border border-slate-200 bg-white px-3 pr-8 text-[11px] text-slate-700 outline-none transition focus:border-[#a5b0ee] focus:ring-2 focus:ring-[#eef1ff] disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-400">{usesColumn ? selectableColumns.map((item) => <option key={item.name} value={item.name}>{item.name}</option>) : <option value="all">All duplicate groups</option>}</select><ChevronDown aria-hidden="true" className="pointer-events-none absolute top-1/2 right-3 size-3.5 -translate-y-1/2 text-slate-400" /></span><span className="mt-1.5 block text-[9px] leading-4 text-slate-400">{usesColumn ? column?.dataType ?? "No matching columns" : `${profile.duplicateGroups} suspected groups`}</span></label>
        </div>

        <label className="block"><span className="mb-1.5 block text-[10px] font-medium text-slate-600">Proposed treatment</span><span className="relative block"><select value={currentStrategy} onChange={(event) => { setStrategy(event.currentTarget.value); setPreview(null); }} className="h-10 w-full appearance-none rounded-lg border border-slate-200 bg-white px-3 pr-8 text-[11px] text-slate-700 outline-none transition focus:border-[#a5b0ee] focus:ring-2 focus:ring-[#eef1ff]">{actionStrategies.map((item) => <option key={item} value={item}>{item}</option>)}</select><ChevronDown aria-hidden="true" className="pointer-events-none absolute top-1/2 right-3 size-3.5 -translate-y-1/2 text-slate-400" /></span></label>

        <div className="flex flex-wrap items-center gap-2 pt-1"><Button type="button" size="sm" onClick={createPreview} className="h-9 bg-[#526de5] text-[10px] hover:bg-[#425bd1]"><ClipboardCheck aria-hidden="true" className="size-3.5" />Preview proposed change</Button>{preview && <Button type="button" variant="ghost" size="sm" onClick={() => setPreview(null)} className="h-9 text-[10px] text-slate-500">Clear preview</Button>}</div>
      </div>

      <div className="min-h-[164px] rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-4">
        {preview ? <div role="status" aria-live="polite">
          <div className="flex items-start gap-2.5"><span className="grid size-7 shrink-0 place-items-center rounded-lg bg-emerald-50 text-emerald-600"><FileCheck2 aria-hidden="true" className="size-3.5" /></span><div><p className="text-[11px] font-semibold text-slate-800">{preview.actionLabel}</p><p className="mt-1 text-[9px] text-slate-500">{preview.column} <span className="mx-1">·</span> {preview.affectedRecords.toLocaleString("en-US")} affected records</p></div></div>
          <p className="mt-3 text-[10px] leading-4 text-slate-600">{preview.expectedImpact}</p>
          <div className="mt-3 flex items-start gap-2 rounded-lg border border-amber-100 bg-amber-50/80 px-2.5 py-2 text-[9px] leading-4 text-amber-800"><Info aria-hidden="true" className="mt-0.5 size-3 shrink-0" /><span>Demonstration preview only. No dataset has been changed, saved or uploaded.</span></div>
        </div> : <div className="flex h-full min-h-[132px] flex-col justify-center">
          <div className="flex items-start gap-2"><span className="grid size-7 shrink-0 place-items-center rounded-lg bg-white text-slate-400 ring-1 ring-slate-200"><AlertTriangle aria-hidden="true" className="size-3.5" /></span><div><p className="text-[11px] font-semibold text-slate-700">Proposed changes will appear here</p><p className="mt-1 text-[9px] leading-4 text-slate-500">Choose an action and treatment, then preview the expected impact on the selected demonstration dataset.</p></div></div>
          <div className="mt-3 flex items-center gap-1.5 text-[9px] text-slate-400"><Check aria-hidden="true" className="size-3 text-emerald-600" />Source records remain unchanged</div>
        </div>}
      </div>
    </div>
  </Card>;
}
