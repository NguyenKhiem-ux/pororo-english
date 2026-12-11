import type { SidebarMenuEntry } from "@/components/layout/admin-sidebar";

export type TeacherView = "overview" | "teaching-schedule" | "assigned-classes" | "attendance" | "gradebook" | "student-progress" | "learning-results";
export type StudentView = "overview" | "my-classes" | "timetable" | "my-attendance" | "my-results" | "registration";
export type StudentRegistrationTab = "classes" | "requests";

export const teacherMenu: SidebarMenuEntry<TeacherView>[] = [
  { id: "overview", label: "Tổng quan", icon: "home", view: "overview" },
  { id: "teaching", label: "Giảng dạy", icon: "book", children: [
    { label: "Lịch dạy", view: "teaching-schedule" },
    { label: "Lớp phụ trách", view: "assigned-classes" },
    { label: "Điểm danh", view: "attendance" },
    { label: "Nhập điểm & Nhận xét", view: "gradebook" },
  ] },
  { id: "tracking", label: "Theo dõi học tập", icon: "clipboard", children: [
    { label: "Tiến độ học viên", view: "student-progress" },
    { label: "Kết quả học tập", view: "learning-results" },
  ] },
];

export const studentMenu: SidebarMenuEntry<StudentView>[] = [
  { id: "overview", label: "Tổng quan", icon: "home", view: "overview" },
  { id: "learning", label: "Học tập", icon: "book", children: [
    { label: "Lớp học của tôi", view: "my-classes" },
    { label: "Thời khóa biểu", view: "timetable" },
    { label: "Chuyên cần", view: "my-attendance" },
    { label: "Kết quả học tập", view: "my-results" },
  ] },
  { id: "registration", label: "Đăng ký học", icon: "users", view: "registration" },
];

function labels<View extends string>(menu: SidebarMenuEntry<View>[]) {
  return new Map<View, string>(menu.flatMap((entry) => entry.view
    ? [[entry.view, entry.label]]
    : (entry.children ?? []).map((child) => [child.view, child.label])));
}

const teacherLabels = labels(teacherMenu);
const studentLabels = labels(studentMenu);

export function parseTeacherView(value: string | null): TeacherView {
  return value && teacherLabels.has(value as TeacherView) ? value as TeacherView : "overview";
}
export function parseStudentView(value: string | null): StudentView {
  if (value === "registration-classes" || value === "registration-requests" || value === "registration-status") return "registration";
  return value && studentLabels.has(value as StudentView) ? value as StudentView : "overview";
}
export function parseStudentRegistrationTab(view: string | null, tab: string | null): StudentRegistrationTab {
  return view === "registration-requests" || view === "registration-status" || (view === "registration" && tab === "requests")
    ? "requests" : "classes";
}
export const teacherViewLabel = (view: TeacherView) => teacherLabels.get(view) ?? "Tổng quan";
export const studentViewLabel = (view: StudentView) => studentLabels.get(view) ?? "Tổng quan";
