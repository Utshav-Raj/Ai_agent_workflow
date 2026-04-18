function getDefaultGrafanaUrl() {
  if (typeof window === "undefined") {
    return "http://localhost:3001";
  }

  const { protocol, hostname } = window.location;
  return `${protocol}//${hostname}:3001`;
}

const GRAFANA_URL = import.meta.env.VITE_GRAFANA_URL || getDefaultGrafanaUrl();

export function ObservabilityPage() {
  return (
    <div className="space-y-6">
      <section className="glass-panel p-6 md:p-8">
        <h1 className="section-title">Observability</h1>
        <p className="mt-2 max-w-3xl text-sm text-slate-600">
          Grafana aggregates Loki logs and Tempo traces so judges can inspect backend requests, worker lifecycles, and async task traces in one place.
        </p>
        <a
          href={GRAFANA_URL}
          className="mt-4 inline-flex rounded-full bg-ink px-4 py-2 text-sm font-semibold text-white"
        >
          Open Grafana
        </a>
      </section>

      <section className="glass-panel overflow-hidden p-2">
        <iframe
          title="Grafana Dashboard"
          src={`${GRAFANA_URL}/d/workflow-overview/workflow-overview?orgId=1&refresh=5s&kiosk`}
          className="h-[720px] w-full rounded-[1.4rem] border-0 bg-white"
        />
      </section>
    </div>
  );
}
