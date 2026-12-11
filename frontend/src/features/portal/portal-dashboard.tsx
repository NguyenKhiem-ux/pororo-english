"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import AdminHeader from "@/components/layout/admin-header";
import AdminSidebar from "@/components/layout/admin-sidebar";
import { parseStudentRegistrationTab, parseStudentView, parseTeacherView, studentMenu, studentViewLabel, teacherMenu, teacherViewLabel, type StudentRegistrationTab, type StudentView, type TeacherView } from "@/features/portal/portal-menu";
import { TeacherScreen } from "@/features/teacher/teacher-views";
import { StudentScreen } from "@/features/student/student-views";
import StudentRegistration from "@/features/student/student-registration";
import type { AttendanceLeaveGuard } from "@/features/teacher/teacher-attendance";

type PortalUser = { id: string; full_name: string; email: string; role: string };
type Props = { token: string; user: PortalUser; onLogout: () => void };

export default function PortalDashboard({ token, user, onLogout }: Props) {
  const teacher = user.role === "teacher";
  const [view, setView] = useState<TeacherView | StudentView>("overview");
  const [registrationTab, setRegistrationTab] = useState<StudentRegistrationTab>("classes");
  const [selectedClassId, setSelectedClassId] = useState("");
  const [teacherSessionId, setTeacherSessionId] = useState("");
  const leaveGuard = useRef<AttendanceLeaveGuard | null>(null);
  const currentUrl = useRef("");
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const read = () => {
      const params = new URLSearchParams(window.location.search);
      setView(teacher ? parseTeacherView(params.get("view")) : parseStudentView(params.get("view")));
      if (!teacher) setRegistrationTab(parseStudentRegistrationTab(params.get("view"), params.get("tab")));
      setSelectedClassId(params.get("class_id") ?? "");
      setTeacherSessionId(teacher ? params.get("session_id") ?? "" : "");
      currentUrl.current = window.location.href;
    };
    const backOrForward = () => {
      if (teacher && leaveGuard.current) {
        const target = window.location.href;
        // Restore the current URL while the user decides whether to discard drafts.
        window.history.pushState(null, "", currentUrl.current);
        leaveGuard.current(() => { window.history.pushState(null, "", target); read(); });
      } else read();
    };
    read();
    window.addEventListener("popstate", backOrForward);
    return () => window.removeEventListener("popstate", backOrForward);
  }, [teacher]);

  const registerLeaveGuard = useCallback((guard: AttendanceLeaveGuard | null) => { leaveGuard.current = guard; }, []);
  const syncAttendanceSelection = useCallback((classId: string, sessionId: string) => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("view") !== "attendance") return;
    params.set("class_id", classId); params.set("session_id", sessionId);
    window.history.replaceState(null, "", `${window.location.pathname}?${params}${window.location.hash}`);
    currentUrl.current = window.location.href;
  }, []);
  function guarded(proceed: () => void) { if (teacher && leaveGuard.current) leaveGuard.current(proceed); else proceed(); }
  function navigate(next: TeacherView | StudentView, classId = "", sessionId = "") {
    guarded(() => {
      const params = new URLSearchParams(window.location.search);
      if (next === "overview") params.delete("view");
      else params.set("view", next);
      if (classId) params.set("class_id", classId);
      else params.delete("class_id");
      setSelectedClassId(classId);
      if (teacher) {
        if (sessionId) params.set("session_id", sessionId);
        else params.delete("session_id");
        setTeacherSessionId(sessionId);
      } else {
        params.delete("tab");
        if (next === "registration") setRegistrationTab("classes");
      }
      const query = params.toString();
      window.history.pushState(null, "", `${window.location.pathname}${query ? `?${query}` : ""}${window.location.hash}`);
      currentUrl.current = window.location.href;
      setView(next);
      setMobileOpen(false);
      document.getElementById("portal-main-content")?.scrollTo({ top: 0 });
    });
  }
  function selectRegistrationTab(tab: StudentRegistrationTab) {
    const url = new URL(window.location.href);
    url.searchParams.set("view", "registration");
    if (tab === "requests") url.searchParams.set("tab", tab);
    else url.searchParams.delete("tab");
    url.searchParams.delete("class_id");
    window.history.replaceState(null, "", url);
    setRegistrationTab(tab);
  }
  const logout = () => guarded(onLogout);

  const roleLabel = teacher ? "Giáo viên" : "Học viên";
  const title = teacher ? teacherViewLabel(view as TeacherView) : studentViewLabel(view as StudentView);
  const fitViewport = teacher || view === "my-classes" || view === "timetable" || view === "my-attendance" || view === "registration";
  return <main className={`flex overflow-hidden bg-pororo-content text-[#173E51] ${fitViewport ? "h-dvh min-h-0" : "h-svh min-h-[640px]"}`}>
    {teacher ? <AdminSidebar key={`teacher-${view}`} activeView={view as TeacherView} menu={teacherMenu} ariaLabel="Điều hướng giáo viên" collapsed={collapsed} mobileOpen={mobileOpen} user={user} onCollapsedChange={setCollapsed} onNavigate={navigate} onCloseMobile={() => setMobileOpen(false)} onLogout={logout} />
      : <AdminSidebar key={`student-${view}`} activeView={view as StudentView} menu={studentMenu} ariaLabel="Điều hướng học viên" collapsed={collapsed} mobileOpen={mobileOpen} user={user} onCollapsedChange={setCollapsed} onNavigate={navigate} onCloseMobile={() => setMobileOpen(false)} onLogout={onLogout} />}
    {mobileOpen && <button type="button" aria-label="Đóng menu" onClick={() => setMobileOpen(false)} className="fixed inset-0 z-40 bg-[#032F3D]/45 lg:hidden" />}
    <section className={`flex min-w-0 flex-1 flex-col ${fitViewport ? "min-h-0" : ""}`}>
      <AdminHeader title={title} user={user} sectionLabel={roleLabel} roleLabel={roleLabel} onToggleSidebar={() => setCollapsed((value) => !value)} onOpenMobile={() => setMobileOpen(true)} onLogout={logout} />
      <div id="portal-main-content" className={`flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8 ${fitViewport ? "relative min-h-0" : ""}`}>
        <div className="mx-auto w-full max-w-[1380px]">
          {view === "overview" ? <section className="rounded-2xl border border-pororo-border bg-pororo-card p-8 shadow-sm sm:p-12">
            <p className="font-bold text-[#087F90]">Pororo English</p>
            <h2 className="mt-3 text-3xl font-extrabold text-[#064B60]">Xin chào, {roleLabel}!</h2>
            <p className="mt-4 text-[#486577]">Chào mừng bạn quay lại hệ thống Pororo English.</p>
          </section> : teacher ? <TeacherScreen key={`${view}:${selectedClassId}:${teacherSessionId}`} token={token} view={view as TeacherView} initialClassId={selectedClassId} initialSessionId={teacherSessionId} onNavigate={navigate} onLeaveGuardChange={registerLeaveGuard} onAttendanceSelectionChange={syncAttendanceSelection} />
            : view === "registration" ? <StudentRegistration token={token} tab={registrationTab} onTabChange={selectRegistrationTab} onViewClass={(id) => navigate("my-classes", id)} />
              : <StudentScreen key={`${view}:${selectedClassId}`} token={token} view={view as StudentView} initialClassId={selectedClassId} onNavigate={navigate} />}
        </div>
      </div>
    </section>
  </main>;
}
