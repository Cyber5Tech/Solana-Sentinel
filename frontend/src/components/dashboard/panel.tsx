import type { ReactNode } from "react";

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow?: string;
  title: string;
  description: string;
  actions?: ReactNode;
}) {
  return (
    <header className="ops-page-header">
      <div className="ops-page-title-block">
        {eyebrow ? <p className="ops-eyebrow">{eyebrow}</p> : null}
        <h1 className="ops-title mt-1">{title}</h1>
        <p className="ops-description mt-1">{description}</p>
      </div>
      {actions ? <div className="ops-page-actions">{actions}</div> : null}
    </header>
  );
}

export function MetricGrid({
  children,
  label,
}: {
  children: ReactNode;
  label?: string;
}) {
  return (
    <section aria-label={label} className="space-y-3">
      {label ? <p className="ops-section-label">{label}</p> : null}
      <div className="ops-metric-grid">{children}</div>
    </section>
  );
}

export function MetricCard({
  label,
  value,
  detail,
}: {
  label: string;
  value: ReactNode;
  detail?: ReactNode;
}) {
  return (
    <div className="ops-metric-card">
      <p className="ops-metric-label">{label}</p>
      <p className="ops-metric-value">{value}</p>
      {detail ? <p className="ops-metric-detail">{detail}</p> : null}
    </div>
  );
}

export function SectionHeading({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 border-b border-[var(--sentinel-border-subtle)] pb-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <h2 className="ops-section-title">{title}</h2>
        {description ? (
          <p className="ops-section-description mt-1">{description}</p>
        ) : null}
      </div>
      {action}
    </div>
  );
}

export function ContextPanel({ children }: { children: ReactNode }) {
  return <aside className="ops-context-panel">{children}</aside>;
}

export function EvidenceNotice({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="ops-notice">
      <span
        aria-hidden="true"
        className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full border border-current text-[10px] font-semibold"
      >
        i
      </span>
      <div>
        <p className="font-medium text-[var(--sentinel-text)]">{title}</p>
        <div className="mt-1 text-[var(--sentinel-text-secondary)]">
          {children}
        </div>
      </div>
    </div>
  );
}

export function Panel({
  id,
  title,
  description,
  badge,
  action,
  children,
  className = "",
}: {
  id?: string;
  title: string;
  description?: string;
  badge?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      id={id}
      className={`ops-data-surface ${className}`}
    >
      <header className="flex flex-col gap-3 border-b border-[var(--sentinel-border-subtle)] px-4 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="ops-section-title">
              {title}
            </h2>
            {badge}
          </div>
          {description ? (
            <p className="ops-section-description mt-1 max-w-4xl">
              {description}
            </p>
          ) : null}
        </div>
        {action}
      </header>
      {children}
    </section>
  );
}

export function EmptyState({
  icon,
  title,
  description,
}: {
  icon: ReactNode;
  title: string;
  description: string;
}) {
  return (
    <div className="flex min-h-44 flex-col items-center justify-center px-6 py-10 text-center">
      <span className="grid h-10 w-10 place-items-center rounded-md border border-[var(--sentinel-border-subtle)] bg-[var(--sentinel-elevated)] text-[var(--sentinel-text-muted)]">
        {icon}
      </span>
      <p className="mt-4 text-xs font-medium text-[var(--sentinel-text)]">{title}</p>
      <p className="mt-1.5 max-w-sm text-xs leading-5 text-[var(--sentinel-text-tertiary)]">
        {description}
      </p>
    </div>
  );
}
