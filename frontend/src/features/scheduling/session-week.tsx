"use client";

import { StaffSessionWeek } from "./admin-session-week";

export function SessionWeek({ token, mode, role = "consultant", selectedClassId, onClassChange }: {
  token: string; mode: "view" | "manage"; role?: "admin" | "consultant";
  selectedClassId?: string; onClassChange?: (classId: string) => void;
}) {
  return <StaffSessionWeek token={token} role={role} readOnly={mode === "view"}
    selectedClassId={selectedClassId} onClassChange={onClassChange} />;
}
