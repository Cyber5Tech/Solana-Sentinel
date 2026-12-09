import type { ReactNode } from "react";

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
      className={`overflow-hidden rounded-xl border border-white/[0.07] bg-[#0b111b] shadow-[inset_0_1px_0_rgba(255,255,255,.025)] ${className}`}
    >
      <header className="flex flex-col gap-3 border-b border-white/[0.07] px-4 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-5">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-sm font-semibold tracking-tight text-slate-100">
              {title}
            </h2>
            {badge}
          </div>
          {description ? (
            <p className="mt-1 text-xs leading-5 text-slate-500">{description}</p>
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
    <div className="flex min-h-48 flex-col items-center justify-center px-6 py-10 text-center">
      <span className="grid h-11 w-11 place-items-center rounded-xl border border-white/[0.07] bg-white/[0.025] text-slate-600">
        {icon}
      </span>
      <p className="mt-4 text-sm font-medium text-slate-300">{title}</p>
      <p className="mt-1.5 max-w-sm text-xs leading-5 text-slate-600">
        {description}
      </p>
    </div>
  );
}
