import type { ReactNode } from "react";

export function FormField({ id, label, error, children, required = false }: {
  id: string; label: string; error?: string; children: ReactNode; required?: boolean;
}) {
  return <div className="space-y-2">
    <label htmlFor={id} className="block text-sm font-semibold">{label}{required && <span aria-hidden="true" className="ml-1 text-red-700">*</span>}</label>
    {children}
    {error && <p id={`${id}-error`} role="alert" className="text-xs text-red-700">{error}</p>}
  </div>;
}

