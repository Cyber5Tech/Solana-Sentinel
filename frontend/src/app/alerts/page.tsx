import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { AlertsWorkspace } from "@/components/dashboard/workspace-pages";

export default function AlertsPage() {
  return (
    <DashboardShell>
      <AlertsWorkspace />
    </DashboardShell>
  );
}
