import { AppShell } from "@/components/layout/app-shell";
import { DataQualityPage } from "@/components/data-quality/data-quality-page";

export default function DataQualityRoute() {
  return (
    <AppShell>
      <DataQualityPage />
    </AppShell>
  );
}
