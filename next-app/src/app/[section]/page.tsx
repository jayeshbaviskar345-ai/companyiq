import Link from "next/link";
import { ArrowLeft, Construction, Sparkles } from "lucide-react";
import { notFound } from "next/navigation";
import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { navigationItems } from "@/lib/navigation";

export default async function WorkspaceSectionPage({ params }: PageProps<"/[section]">) {
  const { section } = await params;
  const item = navigationItems.find((entry) => entry.href === `/${section}`);
  if (!item || item.href === "/") notFound();
  const Icon = item.icon;

  return <AppShell>
    <div className="mx-auto flex min-h-[calc(100vh-150px)] w-full max-w-5xl items-center justify-center">
      <Card className="w-full max-w-xl border-slate-200/80 shadow-[0_12px_40px_rgba(16,24,40,0.05)]">
        <CardContent className="p-7 text-center sm:p-10">
          <div className="mx-auto grid size-14 place-items-center rounded-2xl bg-[#eef1ff] text-[#526de5]"><Icon className="size-6" strokeWidth={1.8} /></div>
          <p className="mt-5 inline-flex items-center gap-1.5 rounded-full bg-violet-50 px-2.5 py-1 text-[10px] font-medium text-violet-700"><Construction className="size-3" />Next in the build sequence</p>
          <h2 className="mt-4 text-xl font-semibold tracking-[-0.035em] text-[#17233d]">{item.label}</h2>
          <p className="mx-auto mt-2 max-w-sm text-sm leading-6 text-slate-500">{item.description} will be designed in a later phase. Your CompanyIQ workspace navigation is ready for this destination.</p>
          <div className="mx-auto mt-5 flex max-w-sm items-center justify-center gap-2 rounded-lg border border-violet-100 bg-violet-50/60 px-3 py-2.5 text-left"><Sparkles className="size-3.5 shrink-0 text-violet-600" /><span className="text-[10px] leading-4 text-violet-800">Only the overview dashboard is implemented in this phase; no backend or live analysis is connected.</span></div>
          <Button variant="outline" className="mt-6 border-slate-200" asChild><Link href="/"><ArrowLeft className="size-3.5" />Back to overview</Link></Button>
        </CardContent>
      </Card>
    </div>
  </AppShell>;
}
