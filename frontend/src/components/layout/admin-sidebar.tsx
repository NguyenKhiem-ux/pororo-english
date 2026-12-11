"use client";

import { useState } from "react";
import BrandLogo from "@/components/shared/brand-logo";
import {
  adminMenu,
  type AdminIconName,
} from "@/features/admin/admin-menu";

export type SidebarMenuEntry<View extends string> = {
  id: string;
  label: string;
  icon: AdminIconName;
  view?: View;
  children?: { label: string; view: View }[];
};

type AdminSidebarProps<View extends string> = {
  activeView: View;
  collapsed: boolean;
  mobileOpen: boolean;
  user: { full_name: string; email: string };
  menu?: readonly SidebarMenuEntry<View>[];
  ariaLabel?: string;
  onCollapsedChange: (collapsed: boolean) => void;
  onNavigate: (view: View) => void;
  onCloseMobile: () => void;
  onLogout: () => void;
};

export function NavIcon({ name, className = "h-6 w-6" }: { name: AdminIconName; className?: string }) {
  const common = {
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.9,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    className,
    "aria-hidden": true,
  };

  if (name === "home") {
    return <svg {...common}><path d="m3 11 9-8 9 8" /><path d="M5 10v10h5v-6h4v6h5V10" /></svg>;
  }
  if (name === "book") {
    return <svg {...common}><path d="M3 5.5A3.5 3.5 0 0 1 6.5 2H11v17H6.5A3.5 3.5 0 0 0 3 22Z" /><path d="M21 5.5A3.5 3.5 0 0 0 17.5 2H13v17h4.5A3.5 3.5 0 0 1 21 22Z" /></svg>;
  }
  if (name === "users") {
    return <svg {...common}><circle cx="9" cy="8" r="3" /><path d="M3.5 20v-1.5A4.5 4.5 0 0 1 8 14h2a4.5 4.5 0 0 1 4.5 4.5V20" /><path d="M16 5.2a3 3 0 0 1 0 5.6M17 14a4 4 0 0 1 4 4v2" /></svg>;
  }
  if (name === "clipboard") {
    return <svg {...common}><rect x="4" y="4" width="16" height="18" rx="2" /><path d="M9 4V2h6v2M8 10h8M8 15h5" /></svg>;
  }
  return <svg {...common}><path d="M4 20V10h4v10M10 20V4h4v16M16 20v-7h4v7" /></svg>;
}

function Chevron({ open }: { open: boolean }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className={`h-5 w-5 shrink-0 stroke-current transition-transform ${open ? "rotate-180" : ""}`} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="m6 9 6 6 6-6" />
    </svg>
  );
}

export default function AdminSidebar<View extends string>({
  activeView,
  collapsed,
  mobileOpen,
  user,
  menu,
  ariaLabel = "Điều hướng quản trị",
  onCollapsedChange,
  onNavigate,
  onCloseMobile,
  onLogout,
}: AdminSidebarProps<View>) {
  const entries = menu ?? (adminMenu as unknown as readonly SidebarMenuEntry<View>[]);
  const [openGroup, setOpenGroup] = useState<string | null>(() => entries.find((entry) => entry.children?.some((child) => child.view === activeView))?.id ?? null);

  function toggleGroup(groupId: string) {
    if (collapsed) onCollapsedChange(false);
    setOpenGroup((current) => (current === groupId ? null : groupId));
  }

  return (
    <aside
      aria-label={ariaLabel}
      className={`fixed inset-y-0 left-0 z-50 flex w-[min(86vw,300px)] flex-col overflow-hidden bg-pororo-sidebar text-pororo-ink transition-[width,transform] duration-300 lg:static lg:z-auto lg:translate-x-0 ${mobileOpen ? "translate-x-0 visible" : "-translate-x-full invisible lg:visible"} ${collapsed ? "lg:w-[88px]" : "lg:w-[276px]"}`}
    >
      <div className="relative flex h-[84px] shrink-0 items-center border-b border-pororo-border px-5 lg:h-[92px]">
        <div className={`min-w-0 max-w-[205px] flex-1 ${collapsed ? "lg:max-w-12" : ""}`}>
          <BrandLogo className="w-full object-contain" />
        </div>
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Đóng menu"
          className="ml-auto grid h-10 w-10 shrink-0 place-items-center rounded-lg text-pororo-ink transition hover:bg-pororo-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pororo-accent lg:hidden"
        >
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="h-6 w-6 stroke-current" strokeWidth="2" strokeLinecap="round"><path d="M6 6l12 12M18 6 6 18" /></svg>
        </button>
      </div>

      <nav className="relative flex-1 overflow-y-auto px-3 py-5 [scrollbar-width:thin] [scrollbar-color:var(--color-pororo-active)_transparent]">
        <ul className="space-y-2">
          {entries.map((entry) => {
            const isOpen = openGroup === entry.id;
            const isActive = entry.view === activeView;
            const hasActiveChild = entry.children?.some((child) => child.view === activeView) ?? false;

            return (
              <li key={entry.id}>
                {entry.view ? (
                  <button
                    type="button"
                    onClick={() => onNavigate(entry.view!)}
                    aria-current={isActive ? "page" : undefined}
                    title={collapsed ? entry.label : undefined}
                    className={`flex min-h-12 w-full items-center gap-3 rounded-xl px-3 text-left font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pororo-accent ${isActive ? "bg-pororo-active text-white" : "text-pororo-ink hover:bg-pororo-hover"} ${collapsed ? "lg:justify-center" : ""}`}
                  >
                    <NavIcon name={entry.icon} />
                    <span className={collapsed ? "lg:hidden" : ""}>{entry.label}</span>
                  </button>
                ) : (
                  <>
                    <button
                      type="button"
                      onClick={() => toggleGroup(entry.id)}
                      aria-expanded={isOpen}
                      aria-controls={`admin-menu-${entry.id}`}
                      title={collapsed ? entry.label : undefined}
                      className={`flex min-h-12 w-full items-center gap-3 rounded-xl border px-3 text-left font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pororo-accent ${hasActiveChild ? "border-transparent bg-pororo-active text-white" : isOpen ? "border-pororo-border bg-pororo-hover text-pororo-ink" : "border-transparent text-pororo-ink hover:bg-pororo-hover"} ${collapsed ? "lg:justify-center" : ""}`}
                    >
                      <NavIcon name={entry.icon} />
                      <span className={`min-w-0 flex-1 ${collapsed ? "lg:hidden" : ""}`}>{entry.label}</span>
                      <span className={`${hasActiveChild ? "text-white" : "text-pororo-active"} ${collapsed ? "lg:hidden" : ""}`}><Chevron open={isOpen} /></span>
                      {collapsed && hasActiveChild && <span aria-hidden="true" className="absolute right-2 hidden h-2 w-2 rounded-full bg-pororo-accent lg:block" />}
                    </button>

                    {isOpen && (
                      <ul id={`admin-menu-${entry.id}`} className={`relative ml-6 mt-1 space-y-1 border-l border-pororo-border py-1 pl-4 ${collapsed ? "lg:hidden" : ""}`}>
                        {entry.children?.map((child) => {
                          const childActive = child.view === activeView;
                          return (
                            <li key={child.view} className={`relative before:absolute before:-left-[21px] before:top-1/2 before:h-2.5 before:w-2.5 before:-translate-y-1/2 before:rounded-full before:border-2 before:border-pororo-border ${childActive ? "before:bg-pororo-accent" : "before:bg-pororo-sidebar"}`}>
                              <button
                                type="button"
                                onClick={() => onNavigate(child.view)}
                                aria-current={childActive ? "page" : undefined}
                                className={`w-full rounded-xl px-3 py-2.5 text-left text-[15px] leading-snug transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pororo-accent ${childActive ? "bg-pororo-active font-bold text-white" : "text-pororo-ink hover:bg-pororo-hover"}`}
                              >
                                {child.label}
                              </button>
                            </li>
                          );
                        })}
                      </ul>
                    )}
                  </>
                )}
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="relative shrink-0 border-t border-pororo-border p-3">
        <div className={`flex items-center gap-3 rounded-xl px-2 py-2 ${collapsed ? "lg:justify-center" : ""}`}>
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-pororo-hover font-extrabold text-pororo-ink" aria-hidden="true">
            {user.full_name.trim().charAt(0).toUpperCase() || "A"}
          </span>
          <div className={`min-w-0 flex-1 ${collapsed ? "lg:hidden" : ""}`}>
            <p className="truncate text-sm font-bold">{user.full_name}</p>
            <p className="truncate text-xs text-pororo-ink">{user.email}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onLogout}
          title={collapsed ? "Đăng xuất" : undefined}
          className={`mt-1 flex min-h-11 w-full items-center gap-3 rounded-xl px-3 text-sm font-semibold text-pororo-ink transition hover:bg-pororo-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pororo-accent ${collapsed ? "lg:justify-center" : ""}`}
        >
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="h-5 w-5 shrink-0 stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M10 17l5-5-5-5M15 12H3" /><path d="M14 3h5a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-5" /></svg>
          <span className={collapsed ? "lg:hidden" : ""}>Đăng xuất</span>
        </button>
      </div>
    </aside>
  );
}
