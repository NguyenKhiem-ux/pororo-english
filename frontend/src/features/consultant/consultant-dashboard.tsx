"use client";

import { useEffect, useState } from "react";
import AdminHeader from "@/components/layout/admin-header";
import AdminSidebar from "@/components/layout/admin-sidebar";
import { consultantMenu, consultantViewLabel, parseConsultantView, type ConsultantView } from "@/features/consultant/consultant-menu";
import { ClassList, SessionWeek } from "@/features/consultant/consultant-views";
import ConsultantEnrollmentManager from "@/features/consultant/consultant-enrollment-manager";
import WeeklyScheduling from "@/features/scheduling/weekly-scheduling";

type ConsultantUser = { full_name: string; email: string; role: string };

export default function ConsultantDashboard({ token, user, onLogout }: {
  token: string;
  user: ConsultantUser;
  onLogout: () => void;
}) {
  const [view, setView] = useState<ConsultantView>("overview");
  const [selectedClassId, setSelectedClassId] = useState<string | null>(null);
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const readView = () => {
      const url = new URL(window.location.href);
      const legacyView = url.searchParams.get("view");
      const next = parseConsultantView(legacyView);
      if (legacyView === "progress" || legacyView === "cancel-makeup") {
        url.searchParams.set("view", next);
        window.history.replaceState(null, "", `${url.pathname}${url.search}${url.hash}`);
      }
      const classId = url.searchParams.get("class_id");
      setSelectedClassId((next === "classes" || next === "schedule") && classId && /^[\da-f]{8}-[\da-f]{4}-[\da-f]{4}-[\da-f]{4}-[\da-f]{12}$/i.test(classId) ? classId.toLowerCase() : null);
      setView(next);
      setMobileOpen(false);
    };
    readView();
    window.addEventListener("popstate", readView);
    return () => window.removeEventListener("popstate", readView);
  }, []);

  function navigate(next: ConsultantView, classId: string | null = null) {
    const params = new URLSearchParams(window.location.search);
    if (next === "overview") params.delete("view");
    else params.set("view", next);
    if (classId) params.set("class_id", classId);
    else params.delete("class_id");
    const query = params.toString();
    window.history.pushState(null, "", `${window.location.pathname}${query ? `?${query}` : ""}${window.location.hash}`);
    setView(next);
    setSelectedClassId(classId);
    setMobileOpen(false);
    document.getElementById("consultant-main-content")?.scrollTo({ top: 0 });
  }

  function selectClass(classId: string | null) {
    const url = new URL(window.location.href);
    if (classId) url.searchParams.set("class_id", classId);
    else url.searchParams.delete("class_id");
    window.history.pushState(null, "", `${url.pathname}${url.search}${url.hash}`);
    setSelectedClassId(classId);
  }

  const sidebarView = (view === "enrollments" || view === "course-reservations") ? "registration-requests" : view;

  return <main className="flex h-svh min-h-[640px] overflow-hidden bg-pororo-content text-[#173E51]">
    <AdminSidebar
      key={sidebarView}
      activeView={sidebarView}
      menu={consultantMenu}
      ariaLabel="Điều hướng tư vấn viên"
      collapsed={collapsed}
      mobileOpen={mobileOpen}
      user={user}
      onCollapsedChange={setCollapsed}
      onNavigate={navigate}
      onCloseMobile={() => setMobileOpen(false)}
      onLogout={onLogout}
    />
    {mobileOpen && <button type="button" aria-label="Đóng menu" onClick={() => setMobileOpen(false)} className="fixed inset-0 z-40 bg-[#032F3D]/45 lg:hidden" />}
    <section className="flex min-w-0 flex-1 flex-col">
      <AdminHeader
        title={consultantViewLabel(view)}
        user={user}
        sectionLabel="Tư vấn viên"
        roleLabel="Tư vấn viên"
        onToggleSidebar={() => setCollapsed((value) => !value)}
        onOpenMobile={() => setMobileOpen(true)}
        onLogout={onLogout}
      />
      <div id="consultant-main-content" className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8">
        <div className="mx-auto w-full max-w-[1380px]">
          {view === "overview" && <section className="rounded-2xl border border-pororo-border bg-pororo-card p-8 shadow-sm sm:p-12">
            <p className="font-bold text-[#087F90]">Pororo English</p>
            <h2 className="mt-3 text-3xl font-extrabold text-[#064B60]">Xin chào, Tư vấn viên!</h2>
            <p className="mt-4 text-[#486577]">Chào mừng bạn quay lại hệ thống Pororo English.</p>
          </section>}
          {view === "classes" && <ClassList token={token} selectedClassId={selectedClassId} onSelectClass={selectClass} onViewSchedule={(id) => navigate("schedule", id)} />}
          {view === "schedule" && <SessionWeek token={token} mode="manage" selectedClassId={selectedClassId ?? ""} onClassChange={(id) => selectClass(id || null)} />}
          {view === "weekly-scheduling" && <WeeklyScheduling token={token} />}
          {(view === "registration-requests" || view === "enrollments" || view === "course-reservations") && <ConsultantEnrollmentManager token={token} activeView={view} onNavigate={navigate} />}
        </div>
      </div>
    </section>
  </main>;
}
