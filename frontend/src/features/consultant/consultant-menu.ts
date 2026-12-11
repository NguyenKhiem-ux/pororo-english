import type { SidebarMenuEntry } from "@/components/layout/admin-sidebar";

export type ConsultantView =
  | "overview"
  | "classes"
  | "schedule"
  | "weekly-scheduling"
  | "registration-requests"
  | "course-reservations"
  | "enrollments";

export const consultantMenu: SidebarMenuEntry<ConsultantView>[] = [
  { id: "overview", label: "Tổng quan", icon: "home", view: "overview" },
  { id: "training", label: "Đào tạo", icon: "book", children: [
    { label: "Danh sách lớp", view: "classes" },
    { label: "Lập lịch theo tuần", view: "weekly-scheduling" },
    { label: "Lịch học", view: "schedule" },
  ] },
  { id: "enrollment", label: "Ghi danh", icon: "clipboard", view: "registration-requests" },
];

const labels = new Map<ConsultantView, string>(consultantMenu.flatMap((entry) =>
  entry.view ? [[entry.view, entry.label]] : (entry.children ?? []).map((child) => [child.view, child.label]),
));

export function parseConsultantView(value: string | null): ConsultantView {
  if (value === "progress") return "classes";
  if (value === "cancel-makeup") return "schedule";
  if (value === "enrollments" || value === "course-reservations") return value;
  return value && labels.has(value as ConsultantView) ? value as ConsultantView : "overview";
}

export function consultantViewLabel(view: ConsultantView): string {
  return labels.get((view === "enrollments" || view === "course-reservations") ? "registration-requests" : view) ?? "Tổng quan";
}
