import type { ComponentProps } from "react";
import { formControlClass } from "./styles";

export function Input({ className = "", ...props }: ComponentProps<"input">) {
  return <input className={`${formControlClass} ${className}`} {...props} />;
}

export function Select({ className = "", ...props }: ComponentProps<"select">) {
  return <select className={`${formControlClass} ${className}`} {...props} />;
}

export function Textarea({ className = "", rows = 4, ...props }: ComponentProps<"textarea">) {
  return <textarea rows={rows} className={`${formControlClass} resize-y whitespace-pre-wrap ${className}`} {...props} />;
}
