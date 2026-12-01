"use client";
import { Check } from "lucide-react";
import { useId } from "react";

interface Opt { value: string; label: string }

/** Single choice. `segmented` = compact row for short labels; otherwise a vertical list. Real radios underneath. */
export function RadioGroup({ legend, hint, options, value, onChange, disabled, segmented, required }: {
  legend: string; hint?: string; options: Opt[]; value: string; onChange: (v: string) => void; disabled?: boolean; segmented?: boolean; required?: boolean;
}) {
  const name = useId();
  return (
    <fieldset disabled={disabled} className="min-w-0">
      <legend className="mb-1 text-sm font-semibold">{legend}{required && <span className="ml-1 text-xs font-normal text-fg-muted">required</span>}</legend>
      {hint && <p className="mb-2 text-sm text-fg-muted">{hint}</p>}
      <div className={segmented ? "flex flex-wrap gap-2" : "grid gap-1.5"}>
        {options.map((o) => (
          <label key={o.value} className="group relative cursor-pointer">
            <input type="radio" name={name} value={o.value} checked={value === o.value} onChange={() => onChange(o.value)} className="peer sr-only" />
            <span className={`flex min-h-10 items-center gap-2 rounded-control border border-control px-3 py-2 text-sm leading-snug transition-colors peer-checked:border-ink peer-checked:bg-ink peer-checked:text-on-dark peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-focus group-hover:bg-paper peer-checked:group-hover:bg-ink peer-disabled:cursor-not-allowed peer-disabled:opacity-60 ${segmented ? "" : "w-full"}`}>
              <Check size={14} aria-hidden className="hidden shrink-0 group-has-[:checked]:block" />
              {o.label}
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export function CheckGroup({ legend, hint, options, values, onChange, disabled, required }: {
  legend: string; hint?: string; options: Opt[]; values: string[]; onChange: (v: string[]) => void; disabled?: boolean; required?: boolean;
}) {
  return (
    <fieldset disabled={disabled} className="min-w-0">
      <legend className="mb-1 text-sm font-semibold">{legend}{required && <span className="ml-1 text-xs font-normal text-fg-muted">select all that apply</span>}</legend>
      {hint && <p className="mb-2 text-sm text-fg-muted">{hint}</p>}
      <div className="grid gap-1.5">
        {options.map((o) => {
          const on = values.includes(o.value);
          return (
            <label key={o.value} className="flex min-h-10 cursor-pointer items-start gap-3 rounded-control border border-line bg-surface px-3 py-2 text-sm leading-snug hover:bg-paper has-[:checked]:border-ink has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-focus has-[:disabled]:opacity-60">
              <input type="checkbox" value={o.value} checked={on} onChange={() => onChange(on ? values.filter((v) => v !== o.value) : [...values, o.value])} className="mt-0.5 size-4 accent-[#1c1c28]" />
              <span>{o.label}</span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
