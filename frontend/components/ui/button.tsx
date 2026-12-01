import type { ButtonHTMLAttributes } from "react";

const base = "inline-flex min-h-10 items-center justify-center gap-2 rounded-control px-4 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-55 active:translate-y-px";
const variants = {
  primary: "bg-ink text-on-dark hover:bg-ink-soft on-dark",
  accent: "bg-accent text-ink hover:brightness-95",
  secondary: "border border-control bg-surface text-fg hover:bg-paper",
  ghost: "text-accent-strong hover:bg-paper underline-offset-2 hover:underline",
  warning: "bg-warning text-white hover:brightness-110",
} as const;

export function Button({ variant = "secondary", className = "", type = "button", ...rest }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof variants }) {
  return <button type={type} className={`${base} ${variants[variant]} ${className}`} {...rest} />;
}
