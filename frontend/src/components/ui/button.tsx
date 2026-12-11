import type { ComponentProps } from "react";
import { buttonStyles } from "./styles";

type ButtonProps = ComponentProps<"button"> & { variant?: keyof typeof buttonStyles };

export function Button({ variant = "primary", type = "button", className = "", ...props }: ButtonProps) {
  return <button type={type} className={`${buttonStyles[variant]} ${className}`} {...props} />;
}
