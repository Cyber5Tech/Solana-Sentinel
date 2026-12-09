import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { InvestigationsWorkspace } from "@/components/dashboard/workspace-pages";

export default function InvestigationsPage() {
  return (
    <DashboardShell>
      <InvestigationsWorkspace />
    </DashboardShell>
  );
}
