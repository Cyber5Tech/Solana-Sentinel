import type { ReactNode } from "react";

type MetricTone = "cyan" | "amber" | "rose" | "emerald";

const toneStyles: Record<
  MetricTone,
  { icon: string; rule: string; glow: string }
> = {
  cyan: {
    icon: "border-cyan-400/15 bg-cyan-400/[0.06] text-cyan-300",
    rule: "bg-cyan-400",
    glow: "shadow-[inset_0_1px_0_rgba(255,255,255,.025)]",
  },
  amber: {
    icon: "border-amber-400/15 bg-amber-400/[0.06] text-amber-300",
    rule: "bg-amber-400",
    glow: "shadow-[inset_0_1px_0_rgba(255,255,255,.025)]",
  },
  rose: {
    icon: "border-rose-400/15 bg-rose-400/[0.06] text-rose-300",
    rule: "bg-rose-400",
    glow: "shadow-[inset_0_1px_0_rgba(255,255,255,.025)]",
  },
  emerald: {
    icon: "border-emerald-400/15 bg-emerald-400/[0.06] text-emerald-300",
    rule: "bg-emerald-400",
    glow: "shadow-[inset_0_1px_0_rgba(255,255,255,.025)]",
  },
};

export function MetricCard({
  label,
  value,
  detail,
  icon,
  tone,
}: {
  label: string;
  value: string;
  detail: string;
  icon: ReactNode;
  tone: MetricTone;
}) {
  const styles = toneStyles[tone];

  return (
    <article
      className={`relative overflow-hidden rounded-xl border border-white/[0.07] bg-[#0b111b] p-4 sm:p-5 ${styles.glow}`}
    >
      <span
        aria-hidden="true"
        className={`absolute inset-x-5 top-0 h-px ${styles.rule} opacity-60`}
      />
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
            {label}
          </p>
          <p className="mt-3 font-mono text-3xl font-semibold tracking-tight text-white">
            {value}
          </p>
        </div>
        <span
          className={`grid h-9 w-9 place-items-center rounded-lg border ${styles.icon}`}
        >
          {icon}
        </span>
      </div>
      <p className="mt-3 text-xs text-slate-500">{detail}</p>
    </article>
  );
}
