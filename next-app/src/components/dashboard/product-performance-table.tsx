import { ArrowUpRight, Medal } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { topProducts } from "@/lib/dashboard-data";

export function ProductPerformanceTable() {
  return <Card className="h-full border-slate-200/80 shadow-[0_1px_2px_rgba(16,24,40,0.03)]">
    <CardContent className="p-5 sm:p-6">
      <div className="mb-4 flex items-start justify-between gap-3"><div><h2 className="text-[13px] font-semibold tracking-[-0.01em] text-[#17233d]">Top-performing products</h2><p className="mt-1 text-[10px] text-slate-400">By revenue · year to date</p></div><span className="rounded-md bg-slate-50 px-2 py-1 text-[9px] font-medium text-slate-500">Top 5</span></div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[430px] border-collapse text-left">
          <thead><tr className="border-b border-slate-100 text-[9px] font-semibold tracking-[0.08em] text-slate-400 uppercase"><th className="w-9 pb-2.5 font-medium">#</th><th className="pb-2.5 font-medium">Product</th><th className="pb-2.5 text-right font-medium">Revenue</th><th className="pb-2.5 text-right font-medium">Change</th></tr></thead>
          <tbody>{topProducts.map((product, index) => <tr key={product.name} className="border-b border-slate-50 last:border-0">
            <td className="py-3 text-[10px] font-medium text-slate-400">{index === 0 ? <Medal className="size-3.5 text-amber-500" /> : String(index + 1).padStart(2, "0")}</td>
            <td className="py-3"><span className="block text-[11px] font-semibold text-slate-700">{product.name}</span><span className="mt-0.5 block text-[9px] text-slate-400">{product.category}</span></td>
            <td className="py-3 text-right text-[11px] font-semibold tabular-nums text-slate-700">${product.revenue}K</td>
            <td className="py-3 text-right"><span className="inline-flex items-center gap-0.5 text-[10px] font-medium text-emerald-700"><ArrowUpRight className="size-3" />{product.change}%</span></td>
          </tr>)}</tbody>
        </table>
      </div>
    </CardContent>
  </Card>;
}
