import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { SentinelWorkspace } from "@/components/dashboard/workspace-pages";

export default function SentinelPage() {
  return (
    <DashboardShell>
      <SentinelWorkspace />
    </DashboardShell>
  );
}
