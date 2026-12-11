"use client";

import { useEffect, useState } from "react";
import AdminHeader from "@/components/layout/admin-header";
import { getAdminViewLabel, parseAdminView, type AdminView } from "@/features/admin/admin-menu";
import AdminSidebar from "@/components/layout/admin-sidebar";
import ClassManager from "@/features/admin/class-manager";
import CourseManager from "@/features/admin/course-manager";
import LearningResultManager from "@/features/admin/learning-result-manager";
import AdminEnrollmentManager from "@/features/registration/admin-enrollment-manager";
import RoomAllocationManager from "@/features/admin/room-allocation-manager";
import { AdminSessionWeek } from "@/features/scheduling/admin-session-week";
import RoomManager from "@/features/admin/room-manager";
import TeacherAssignmentManager from "@/features/admin/teacher-assignment-manager";
import AccountManager from "@/features/admin/account-manager";
import AccountApprovalManager from "@/features/admin/account-approval-manager";
import AttendanceManager from "@/features/attendance/attendance-manager";

type AdminUser = {
  id: string;
  full_name: string;
  email: string;
  role: string;
  status: string;
};

type AdminDashboardProps = {
  token: string;
  user: AdminUser;
  onLogout: () => void;
};

export default function AdminDashboard({
  token,
  user,
  onLogout,
}: AdminDashboardProps) {
  const [activeView, setActiveView] = useState<AdminView>("overview");
  const [attendanceClassId, setAttendanceClassId] = useState<string | null>(null);
  const [resultClassId, setResultClassId] = useState<string | null>(null);
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const readView = () => {
      const params = new URLSearchParams(window.location.search);
      const view = parseAdminView(params.get("view"));
      setActiveView(view);
      setAttendanceClassId(view === "attendance" ? params.get("attendance_class") || null : null);
      setResultClassId(view === "learning-results" ? params.get("result_class") || null : null);
    };
    readView();
    window.addEventListener("popstate", readView);
    return () => window.removeEventListener("popstate", readView);
  }, []);

  function navigate(view: AdminView, classId: string | null = null) {
    const params = new URLSearchParams(window.location.search);
    if (view === "overview") params.delete("view");
    else params.set("view", view);
    if (view === "attendance" && classId) params.set("attendance_class", classId);
    else params.delete("attendance_class");
    if (view === "learning-results" && classId) params.set("result_class", classId);
    else params.delete("result_class");
    const query = params.toString();
    window.history.pushState(null, "", `${window.location.pathname}${query ? `?${query}` : ""}${window.location.hash}`);
    setActiveView(view);
    setAttendanceClassId(view === "attendance" ? classId : null);
    setResultClassId(view === "learning-results" ? classId : null);
    setMobileOpen(false);
    document.getElementById("admin-main-content")?.scrollTo({ top: 0, behavior: "smooth" });
  }

  const title = getAdminViewLabel(activeView);

  return (
    <main className="flex h-svh min-h-[640px] overflow-hidden bg-pororo-content text-[#173E51]">
      <AdminSidebar
        key={activeView}
        activeView={(activeView === "enrollments" || activeView === "course-reservations") ? "registration-requests" : activeView}
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        user={user}
        onCollapsedChange={setCollapsed}
        onNavigate={navigate}
        onCloseMobile={() => setMobileOpen(false)}
        onLogout={onLogout}
      />

      {mobileOpen && (
        <button
          type="button"
          aria-label="Đóng menu"
          onClick={() => setMobileOpen(false)}
          className="fixed inset-0 z-40 bg-[#032F3D]/45 lg:hidden"
        />
      )}

      <section className="flex min-w-0 flex-1 flex-col">
        <AdminHeader
          title={title}
          user={user}
          onToggleSidebar={() => setCollapsed((value) => !value)}
          onOpenMobile={() => setMobileOpen(true)}
          onLogout={onLogout}
        />

        <div id="admin-main-content" className="relative flex-1 overflow-y-auto overflow-x-hidden">
          <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
            <div className="absolute -bottom-28 -right-24 h-80 w-[42rem] rotate-[-8deg] rounded-[50%] bg-pororo-hover/80" />
            <div className="absolute -bottom-40 right-40 h-80 w-[40rem] rotate-[-8deg] rounded-[50%] bg-pororo-hover/55" />
          </div>
          <div className="relative mx-auto w-full max-w-[1540px] p-4 sm:p-6 lg:p-8">
            {activeView === "overview" ? (
              <WelcomePanel name={user.full_name} />
            ) : activeView === "courses" ? (
              <CourseManager token={token} />
            ) : activeView === "classes" ? (
              <ClassManager token={token} />
            ) : activeView === "rooms" ? (
              <RoomManager token={token} />
            ) : activeView === "learning-results" ? (
              <LearningResultManager token={token} classId={resultClassId} onClassChange={(id) => navigate("learning-results", id)} />
            ) : (
              <div className="dashboard-business rounded-2xl border border-pororo-border bg-pororo-card p-4 shadow-[0_4px_14px_rgba(6,75,96,0.06)] sm:p-6 lg:p-8">
                {renderView(activeView, token, navigate, attendanceClassId)}
              </div>
            )}
          </div>
        </div>
      </section>
    </main>
  );
}

function renderView(view: AdminView, token: string, onNavigate: (view: AdminView, classId?: string | null) => void, attendanceClassId: string | null) {
  if (view === "attendance") return <AttendanceManager token={token} classId={attendanceClassId} onClassChange={(id) => onNavigate("attendance", id)} />;
  if (view === "schedules") return <AdminSessionWeek token={token} />;
  if (view === "classes") return <ClassManager token={token} />;
  if (view === "students") return <AccountManager key="students" token={token} role="student" />;
  if (view === "teachers") return <AccountManager key="teachers" token={token} role="teacher" />;
  if (view === "consultants") return <AccountManager key="consultants" token={token} role="consultant" />;
  if (view === "room-allocation") return <RoomAllocationManager token={token} />;
  if (view === "teacher-assignments") return <TeacherAssignmentManager token={token} />;
  if (view === "registration-requests" || view === "enrollments" || view === "course-reservations") {
    return <AdminEnrollmentManager token={token} activeView={view} onNavigate={onNavigate} />;
  }
  if (view === "account-approvals") return <AccountApprovalManager token={token} />;
  return null;
}

function WelcomePanel({ name }: { name: string }) {
  const firstName = name.trim().split(/\s+/).at(-1) || "Admin";
  return (
    <section className="relative min-h-[340px] overflow-hidden rounded-[24px] border border-pororo-border bg-pororo-card px-6 py-10 shadow-[0_5px_18px_rgba(6,75,96,0.06)] sm:px-10 sm:py-14 lg:flex lg:min-h-[390px] lg:items-center lg:justify-between lg:px-16">
      <div aria-hidden="true" className="absolute -left-16 -top-20 h-56 w-56 rounded-full bg-[#EAF8FA]" />
      <div className="relative z-10 max-w-2xl">
        <div className="mb-5 flex items-center gap-2 text-[#FFBF24]">
          <span className="h-2 w-7 rotate-[38deg] rounded-full bg-current" />
          <span className="h-2 w-9 -rotate-[75deg] rounded-full bg-current" />
          <span className="h-2 w-7 -rotate-[25deg] rounded-full bg-current" />
        </div>
        <p className="text-sm font-extrabold uppercase tracking-[0.18em] text-[#087F90]">Pororo English</p>
        <h2 className="mt-3 text-[clamp(2.3rem,5vw,4.7rem)] font-black leading-[1.04] tracking-[-0.045em] text-[#064B60]">
          Xin chào, {firstName}!
        </h2>
        <span aria-hidden="true" className="mt-4 block h-2 w-40 -rotate-2 rounded-full bg-[#FFBF24]" />
        <p className="mt-7 max-w-xl text-lg leading-relaxed text-[#486577] sm:text-xl">
          Chào mừng bạn quay lại hệ thống Pororo English.
        </p>
      </div>

      <div className="relative mx-auto mt-10 w-full max-w-[360px] lg:mx-0 lg:mt-0 lg:w-[36%] lg:min-w-[300px]" aria-hidden="true">
        <svg viewBox="0 0 420 300" fill="none" className="h-auto w-full">
          <path d="M40 170c-16-54 31-104 88-94 31-55 113-53 142 4 58-19 119 22 112 83 39 15 45 70 11 94H59c-43-17-52-66-19-87Z" fill="#D9F1F4" />
          <rect x="91" y="189" width="235" height="59" rx="18" fill="#FFBF24" />
          <path d="M104 189h184c18 0 33 13 36 30H122c-18 0-30-13-18-30Z" fill="#FFD766" />
          <rect x="116" y="139" width="222" height="58" rx="18" fill="#0D9DB7" />
          <path d="M133 147h155c17 0 31 11 36 27H145c-16 0-26-11-12-27Z" fill="#EAF8FA" />
          <path d="m112 93 111-47 111 47-111 49-111-49Z" fill="#075B7B" />
          <path d="m126 96 97 42 97-42v34l-97 40-97-40V96Z" fill="#087F90" />
          <path d="m223 46 88 39v51" stroke="#FFBF24" strokeWidth="10" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx="311" cy="145" r="13" fill="#FFBF24" />
        </svg>
      </div>
    </section>
  );
}

