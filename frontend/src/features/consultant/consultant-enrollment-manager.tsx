"use client";

import { StaffEnrollmentManager } from "@/features/registration/admin-enrollment-manager";

type EnrollmentTab = "registration-requests" | "enrollments" | "course-reservations";

export default function ConsultantEnrollmentManager({ token, activeView, onNavigate }: {
  token: string; activeView: EnrollmentTab; onNavigate: (view: EnrollmentTab) => void;
}) {
  return <StaffEnrollmentManager token={token} role="consultant" activeView={activeView} onNavigate={onNavigate} />;
}
