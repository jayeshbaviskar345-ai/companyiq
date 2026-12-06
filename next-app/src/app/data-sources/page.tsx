import { AppShell } from "@/components/layout/app-shell";
import { DataSourcesPage } from "@/components/data-sources/data-sources-page";

export default function DataSourcesRoute() {
  return (
    <AppShell>
      <DataSourcesPage />
    </AppShell>
  );
}
