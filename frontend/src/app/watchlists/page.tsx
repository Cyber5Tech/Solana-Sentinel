import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { WatchlistsWorkspace } from "@/components/dashboard/workspace-pages";

export default function WatchlistsPage() {
  return (
    <DashboardShell>
      <WatchlistsWorkspace />
    </DashboardShell>
  );
}
