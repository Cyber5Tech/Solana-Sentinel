import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { ThreatIntelligenceWorkspace } from "@/components/dashboard/workspace-pages";

export default function ThreatIntelligencePage() {
  return (
    <DashboardShell>
      <ThreatIntelligenceWorkspace />
    </DashboardShell>
  );
}
