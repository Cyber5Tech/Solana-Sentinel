import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { WatchtowerWorkspace } from "@/components/dashboard/workspace-pages";

export const instant = false;

export default function WatchtowerPage() {
  return (
    <DashboardShell>
      <WatchtowerWorkspace />
    </DashboardShell>
  );
}
