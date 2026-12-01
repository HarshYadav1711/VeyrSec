import type { ReactNode } from "react";

const tones = {
  neutral: "bg-paper text-fg border-line",
  success: "bg-success-tint text-success border-success/30",
  warning: "bg-warning-tint text-warning border-warning/30",
  danger: "bg-danger-tint text-danger border-danger/30",
  info: "bg-info-tint text-info border-info/30",
  dark: "bg-ink-soft text-on-dark border-white/15",
} as const;

/** Colour never carries meaning alone: every chip has text, usually with an icon. */
export function Chip({ tone = "neutral", icon, children, mono = false }: { tone?: keyof typeof tones; icon?: ReactNode; children: ReactNode; mono?: boolean }) {
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-control border px-1.5 py-0.5 text-xs font-medium ${mono ? "font-mono" : ""} ${tones[tone]}`}>
      {icon}{children}
    </span>
  );
}
