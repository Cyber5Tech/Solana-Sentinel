import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { DemoModeWorkspace } from "@/components/demo/demo-mode-workspace";

export default function DemoPage() {
  return (
    <DashboardShell>
      <DemoModeWorkspace />
    </DashboardShell>
  );
}
