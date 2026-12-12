import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { WatchlistsWorkspace } from "@/components/dashboard/workspace-pages";

export const instant = false;

export default function WatchlistsPage() {
  return (
    <DashboardShell>
      <WatchlistsWorkspace />
    </DashboardShell>
  );
}
