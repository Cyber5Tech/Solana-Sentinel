import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { SettingsWorkspace } from "@/components/dashboard/workspace-pages";

export default function SettingsPage() {
  return (
    <DashboardShell>
      <SettingsWorkspace />
    </DashboardShell>
  );
}
