import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { HolderIntelligenceWorkspace } from "@/components/dashboard/workspace-pages";

export const instant = false;

export default function HolderIntelligencePage() {
  return (
    <DashboardShell>
      <HolderIntelligenceWorkspace />
    </DashboardShell>
  );
}
