"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Bell,
  BarChart3,
  ChevronDown,
  ChevronsLeft,
  ChevronsRight,
  CircleHelp,
  Menu,
  Settings,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { getNavigationItem, navigationItems } from "@/lib/navigation";

interface AppShellProps {
  children: ReactNode;
}

export function AppShell({ children }: AppShellProps) {
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [openMenu, setOpenMenu] = useState<"workspace" | "notifications" | "profile" | null>(null);
  const currentItem = getNavigationItem(pathname);
  const currentLabel = currentItem?.label ?? "CompanyIQ";

  function toggleMenu(menu: typeof openMenu) {
    setOpenMenu((current) => (current === menu ? null : menu));
  }

  return (
    <div className="min-h-screen bg-[#f6f8fb]">
      {mobileOpen && (
        <button
          type="button"
          aria-label="Close navigation menu"
          className="fixed inset-0 z-40 bg-slate-950/35 md:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex w-[264px] flex-col border-r border-slate-200/80 bg-white transition-[width,transform] duration-200 ease-out",
          collapsed && "md:w-[76px]",
          mobileOpen ? "translate-x-0" : "-translate-x-full md:translate-x-0",
        )}
        aria-label="Main navigation"
      >
        <div className="flex h-[72px] items-center gap-3 border-b border-slate-100 px-5">
          <div className="grid size-9 shrink-0 place-items-center rounded-[11px] bg-[#526de5] text-white shadow-[0_3px_8px_rgba(82,109,229,0.22)]">
            <BarChart3 aria-hidden="true" className="size-[19px]" strokeWidth={2.2} />
          </div>
          <div className={cn("min-w-0 flex-1 transition-opacity", collapsed && "md:hidden")}>
            <div className="text-[15px] font-semibold tracking-[-0.04em] text-[#17233d]">
              Company<span className="font-normal text-slate-500">IQ</span>
            </div>
            <div className="mt-0.5 text-[10px] font-medium tracking-[0.1em] text-slate-400 uppercase">Business intelligence</div>
          </div>
          <button
            type="button"
            className="ml-auto grid size-8 place-items-center rounded-lg text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 md:hidden"
            aria-label="Close navigation"
            onClick={() => setMobileOpen(false)}
          >
            <X className="size-4" />
          </button>
        </div>

        <div className={cn("px-4 pt-5 pb-2", collapsed && "md:px-3")}>
          <div className={cn("mb-2 px-2 text-[10px] font-semibold tracking-[0.13em] text-slate-400 uppercase", collapsed && "md:hidden")}>Workspace</div>
          <div className={cn("flex items-center gap-3 rounded-xl border border-slate-200/80 bg-slate-50/80 px-3 py-2.5", collapsed && "md:justify-center md:px-0")}>
            <div className="grid size-8 shrink-0 place-items-center rounded-lg bg-[#e9edff] text-[11px] font-semibold text-[#485fcd]">LL</div>
            <div className={cn("min-w-0 flex-1", collapsed && "md:hidden")}>
              <p className="truncate text-xs font-semibold text-slate-800">CompanyIQ Workspace</p>
              <p className="mt-0.5 truncate text-[10px] text-slate-500">Live data workspace</p>
            </div>
            <span className={cn("text-slate-400", collapsed && "md:hidden")}><ChevronDown className="size-3.5" /></span>
          </div>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Workspace sections">
          <div className={cn("px-3 pb-2 text-[10px] font-semibold tracking-[0.13em] text-slate-400 uppercase", collapsed && "md:hidden")}>Workspace</div>
          {navigationItems.map(({ label, href, icon: Icon }) => {
            const active = pathname === href || (href !== "/" && pathname.startsWith(`${href}/`));
            return (
              <Link
                key={href}
                href={href}
                onClick={() => setMobileOpen(false)}
                aria-current={active ? "page" : undefined}
                title={collapsed ? label : undefined}
                className={cn(
                  "group relative flex min-h-10 items-center gap-3 rounded-lg px-3 text-[13px] font-medium transition-all duration-150",
                  collapsed && "md:justify-center md:px-0",
                  active
                    ? "bg-[#eef1ff] text-[#425bd1]"
                    : "text-slate-600 hover:bg-slate-50 hover:text-slate-900",
                )}
              >
                <Icon aria-hidden="true" className={cn("size-[17px] shrink-0", active ? "text-[#526de5]" : "text-slate-400 group-hover:text-slate-600")} strokeWidth={1.9} />
                <span className={cn("truncate", collapsed && "md:hidden")}>{label}</span>
                {active && <span className="absolute inset-y-2 left-0 w-[3px] rounded-r-full bg-[#526de5]" />}
                {collapsed && <span className="pointer-events-none absolute left-[calc(100%+10px)] z-[60] hidden whitespace-nowrap rounded-md bg-slate-900 px-2.5 py-1.5 text-[11px] font-medium text-white opacity-0 shadow-lg transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100 md:block">{label}</span>}
              </Link>
            );
          })}
          <div className="mx-2 my-4 border-t border-slate-100" />
          <Link href="/settings" className={cn("group flex min-h-10 items-center gap-3 rounded-lg px-3 text-[13px] font-medium text-slate-500 transition hover:bg-slate-50 hover:text-slate-800", collapsed && "md:justify-center md:px-0")} title={collapsed ? "Help & support" : undefined}>
            <CircleHelp aria-hidden="true" className="size-[17px] shrink-0 text-slate-400 group-hover:text-slate-600" strokeWidth={1.9} />
            <span className={cn(collapsed && "md:hidden")}>Help &amp; support</span>
          </Link>
        </nav>

        <div className="border-t border-slate-100 p-3">
          <div className={cn("flex items-center gap-3 rounded-xl px-2 py-2", collapsed && "md:justify-center md:px-0")}>
            <div className="grid size-8 shrink-0 place-items-center rounded-full bg-[#e9f3f1] text-[10px] font-semibold text-[#31786f]">JB</div>
            <div className={cn("min-w-0 flex-1", collapsed && "md:hidden")}>
              <p className="truncate text-xs font-semibold text-slate-800">Jayesh Baviskar</p>
              <p className="truncate text-[10px] text-slate-500">Workspace owner</p>
            </div>
            <Settings className={cn("size-4 text-slate-400", collapsed && "md:hidden")} />
          </div>
          <button
            type="button"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="mt-2 hidden h-8 w-full items-center justify-center rounded-lg text-slate-400 transition hover:bg-slate-50 hover:text-slate-700 md:flex"
            onClick={() => setCollapsed((value) => !value)}
          >
            {collapsed ? <ChevronsRight className="size-4" /> : <><ChevronsLeft className="size-4" /><span className="ml-2 text-[11px]">Collapse sidebar</span></>}
          </button>
        </div>
      </aside>

      <div className={cn("min-h-screen transition-[padding] duration-200", collapsed ? "md:pl-[76px]" : "md:pl-[264px]")}>
        <header className="sticky top-0 z-30 flex h-[72px] items-center justify-between border-b border-slate-200/80 bg-white/95 px-4 backdrop-blur sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              aria-label="Open navigation menu"
              className="grid size-9 shrink-0 place-items-center rounded-lg border border-slate-200 text-slate-600 transition hover:bg-slate-50 md:hidden"
              onClick={() => setMobileOpen(true)}
            ><Menu className="size-4" /></button>
            <div className="min-w-0">
              <div className="mb-1 hidden items-center gap-1.5 text-[10px] text-slate-400 sm:flex">
                <span>CompanyIQ</span><span>/</span><span className="text-slate-500">{currentLabel}</span>
              </div>
              <h1 className="truncate text-[15px] font-semibold tracking-[-0.02em] text-[#17233d]">{currentLabel}</h1>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <div className="relative">
              <Button variant="ghost" size="sm" className="h-9 gap-2 px-2.5 text-xs text-slate-600" onClick={() => toggleMenu("workspace")} aria-expanded={openMenu === "workspace"}>
                <span className="grid size-5 place-items-center rounded bg-[#eef1ff] text-[9px] font-bold text-[#526de5]">LL</span>
                <span className="hidden md:inline">CompanyIQ Workspace</span><ChevronDown className="size-3.5 text-slate-400" />
              </Button>
              {openMenu === "workspace" && <MenuPanel className="right-0 w-56">
                <p className="px-3 pb-2 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">Your workspaces</p>
                <MenuRow label="CompanyIQ Workspace" detail="Current workspace" selected />
                <Link href="/data-sources" onClick={() => setOpenMenu(null)} className="block rounded-lg px-3 py-2 text-xs font-medium text-[#526de5] transition hover:bg-[#f5f6ff]">Manage datasets</Link>
              </MenuPanel>}
            </div>

            <div className="relative">
              <button type="button" aria-label="Notifications" aria-expanded={openMenu === "notifications"} onClick={() => toggleMenu("notifications")} className="relative grid size-9 place-items-center rounded-lg border border-slate-200 bg-white text-slate-500 transition hover:border-slate-300 hover:bg-slate-50 hover:text-slate-700">
                <Bell aria-hidden="true" className="size-[17px]" strokeWidth={1.8} />
                <span className="absolute top-[7px] right-[7px] size-1.5 rounded-full bg-[#526de5] ring-2 ring-white" />
              </button>
              {openMenu === "notifications" && <MenuPanel className="right-0 w-72">
                <div className="flex items-center justify-between px-3 pb-2"><p className="text-xs font-semibold text-slate-800">Notifications</p><span className="rounded-full bg-[#eef1ff] px-2 py-0.5 text-[10px] font-medium text-[#526de5]">2 new</span></div>
                <MenuRow label="Dataset is ready" detail="Q4_orders_export.csv · just now" href="/data-sources" onClick={() => setOpenMenu(null)} />
                <MenuRow label="Your monthly report is ready" detail="Generated yesterday" href="/reports" onClick={() => setOpenMenu(null)} />
              </MenuPanel>}
            </div>

            <div className="relative">
              <button type="button" aria-label="Open user profile menu" aria-expanded={openMenu === "profile"} onClick={() => toggleMenu("profile")} className="flex items-center gap-2 rounded-full p-0.5 pl-1 transition hover:bg-slate-50">
                <span className="grid size-8 place-items-center rounded-full bg-[#e9f3f1] text-[10px] font-semibold text-[#31786f]">JB</span>
                <ChevronDown className="hidden size-3 text-slate-400 sm:block" />
              </button>
              {openMenu === "profile" && <MenuPanel className="right-0 w-56">
                <MenuRow label="Jayesh Baviskar" detail="jayesh@lumaliving.com" />
                <div className="my-1 border-t border-slate-100" />
                <Link href="/settings" className="block rounded-lg px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50">Account settings</Link>
              </MenuPanel>}
            </div>
          </div>
        </header>
        <main className="px-4 py-6 sm:px-6 sm:py-8 lg:px-8 lg:py-9">{children}</main>
      </div>
    </div>
  );
}

function MenuPanel({ children, className }: { children: ReactNode; className: string }) {
  return <div className={cn("absolute top-full z-50 mt-2 rounded-xl border border-slate-200 bg-white p-2 shadow-[0_12px_35px_rgba(24,39,75,0.13)]", className)}>{children}</div>;
}

function MenuRow({ label, detail, selected = false, href, onClick }: { label: string; detail: string; selected?: boolean; href?: string; onClick?: () => void }) {
  const content = <><span><span className="block text-xs font-medium text-slate-700">{label}</span><span className="mt-0.5 block text-[10px] text-slate-400">{detail}</span></span>{selected && <span className="mt-1.5 size-1.5 rounded-full bg-[#526de5]" />}</>;
  const className = "flex w-full items-start justify-between gap-3 rounded-lg px-3 py-2 text-left transition hover:bg-slate-50";
  return href ? <Link href={href} onClick={onClick} className={className}>{content}</Link> : <button type="button" onClick={onClick} className={className}>{content}</button>;
}
