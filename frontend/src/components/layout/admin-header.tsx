"use client";

type AdminHeaderProps = {
  title: string;
  user: { full_name: string; role: string };
  sectionLabel?: string;
  roleLabel?: string;
  onToggleSidebar: () => void;
  onOpenMobile: () => void;
  onLogout: () => void;
};

export default function AdminHeader({ title, user, sectionLabel = "Quản trị", roleLabel = "Quản trị viên", onToggleSidebar, onOpenMobile, onLogout }: AdminHeaderProps) {
  return (
    <header className="sticky top-0 z-30 flex h-[76px] shrink-0 items-center gap-3 border-b border-pororo-border bg-pororo-header text-pororo-ink px-4 sm:px-6 lg:h-[84px] lg:px-8">
      <button
        type="button"
        onClick={onOpenMobile}
        aria-label="Mở menu"
        className="grid h-11 w-11 shrink-0 place-items-center rounded-xl text-pororo-ink transition hover:bg-pororo-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pororo-active lg:hidden"
      >
        <MenuIcon />
      </button>
      <button
        type="button"
        onClick={onToggleSidebar}
        aria-label="Thu gọn hoặc mở rộng sidebar"
        className="hidden h-11 w-11 shrink-0 place-items-center rounded-xl text-pororo-ink transition hover:bg-pororo-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pororo-active lg:grid"
      >
        <MenuIcon />
      </button>

      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.12em] text-pororo-ink sm:text-sm">
          <span>{sectionLabel}</span>
          <span aria-hidden="true">/</span>
          <span className="truncate text-pororo-ink">{title}</span>
        </div>
        <h1 className="mt-0.5 truncate text-lg font-extrabold text-pororo-ink sm:text-xl">{title}</h1>
      </div>

      <div className="hidden items-center gap-3 border-l border-pororo-border pl-5 sm:flex">
        <span className="grid h-10 w-10 place-items-center rounded-full bg-pororo-hover font-extrabold text-pororo-ink" aria-hidden="true">
          {user.full_name.trim().charAt(0).toUpperCase() || "A"}
        </span>
        <div className="hidden min-w-0 xl:block">
          <p className="max-w-44 truncate text-sm font-bold text-pororo-ink">{user.full_name}</p>
          <p className="text-xs font-medium text-pororo-ink">{roleLabel}</p>
        </div>
      </div>

      <button
        type="button"
        onClick={onLogout}
        aria-label="Đăng xuất"
        title="Đăng xuất"
        className="grid h-11 w-11 shrink-0 place-items-center rounded-xl text-pororo-ink transition hover:bg-pororo-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pororo-active"
      >
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="h-5 w-5 stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M10 17l5-5-5-5M15 12H3" /><path d="M14 3h5a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-5" /></svg>
      </button>
    </header>
  );
}

function MenuIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="h-6 w-6 stroke-current" strokeWidth="2.2" strokeLinecap="round">
      <path d="M4 6h16M4 12h16M4 18h16" />
    </svg>
  );
}
