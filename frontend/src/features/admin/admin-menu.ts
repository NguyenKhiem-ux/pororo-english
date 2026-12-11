export type AdminView =
  | "overview"
  | "courses"
  | "classes"
  | "rooms"
  | "room-allocation"
  | "teacher-assignments"
  | "schedules"
  | "students"
  | "teachers"
  | "consultants"
  | "account-approvals"
  | "registration-requests"
  | "course-reservations"
  | "enrollments"
  | "attendance"
  | "learning-results";

export type AdminIconName = "home" | "book" | "users" | "clipboard" | "chart";

export type AdminMenuEntry = {
  id: string;
  label: string;
  icon: AdminIconName;
  view?: AdminView;
  children?: { label: string; view: AdminView }[];
};

export const adminMenu: AdminMenuEntry[] = [
  { id: "overview", label: "Tổng quan", icon: "home", view: "overview" },
  {
    id: "training",
    label: "Đào tạo",
    icon: "book",
    children: [
      { label: "Khóa học", view: "courses" },
      { label: "Lớp học", view: "classes" },
      { label: "Phòng học", view: "rooms" },
      { label: "Phân bổ phòng học", view: "room-allocation" },
      { label: "Phân công giáo viên", view: "teacher-assignments" },
      { label: "Lịch học", view: "schedules" },
    ],
  },
  {
    id: "people",
    label: "Nhân sự & Học viên",
    icon: "users",
    children: [
      { label: "Học viên", view: "students" },
      { label: "Giáo viên", view: "teachers" },
      { label: "Tư vấn viên", view: "consultants" },
      { label: "Phê duyệt tài khoản", view: "account-approvals" },
    ],
  },
  {
    id: "enrollment",
    label: "Ghi danh",
    icon: "clipboard",
    view: "registration-requests",
  },
  {
    id: "progress",
    label: "Theo dõi học tập",
    icon: "chart",
    children: [
      { label: "Điểm danh", view: "attendance" },
      { label: "Kết quả học tập", view: "learning-results" },
    ],
  },
];

const viewLabels = new Map<AdminView, string>(
  adminMenu.flatMap((entry) =>
    entry.view
      ? [[entry.view, entry.label]]
      : (entry.children ?? []).map((child) => [child.view, child.label]),
  ),
);

// Keep the existing enrollment URL as the second tab of the same screen.
viewLabels.set("enrollments", "Ghi danh");
viewLabels.set("course-reservations", "Ghi danh");

export function parseAdminView(value: string | null): AdminView {
  return value && viewLabels.has(value as AdminView) ? (value as AdminView) : "overview";
}

export function getAdminViewLabel(view: AdminView) {
  return viewLabels.get(view) ?? "Tổng quan";
}

export function getAdminViewGroup(view: AdminView) {
  return adminMenu.find((entry) => entry.children?.some((child) => child.view === view))?.id ?? null;
}
