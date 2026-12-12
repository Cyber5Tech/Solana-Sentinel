import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { MintInspectorWorkspace } from "@/components/dashboard/workspace-pages";

export const instant = false;

export default function MintInspectorPage() {
  return (
    <DashboardShell>
      <MintInspectorWorkspace />
    </DashboardShell>
  );
}
