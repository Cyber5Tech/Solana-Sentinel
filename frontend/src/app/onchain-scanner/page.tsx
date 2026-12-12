import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { OnchainScannerWorkspace } from "@/components/dashboard/workspace-pages";

export const instant = false;

export default function OnchainScannerPage() {
  return (
    <DashboardShell>
      <OnchainScannerWorkspace />
    </DashboardShell>
  );
}
