import { DashboardProvider } from "@/components/dashboard-provider";
import { Shell } from "@/components/shell";

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <DashboardProvider>
      <Shell>{children}</Shell>
    </DashboardProvider>
  );
}