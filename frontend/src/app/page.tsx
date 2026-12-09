import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { OverviewDashboard } from "@/components/dashboard/overview-dashboard";

export default function Home() {
  return (
    <DashboardShell>
      <OverviewDashboard />
    </DashboardShell>
  );
}
