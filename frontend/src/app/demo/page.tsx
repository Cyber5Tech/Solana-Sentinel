import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { DemoModeWorkspace } from "@/components/demo/demo-mode-workspace";

export const instant = false;

export default function DemoPage() {
  return (
    <DashboardShell>
      <DemoModeWorkspace />
    </DashboardShell>
  );
}
