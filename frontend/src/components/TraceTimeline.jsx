export function TraceTimeline({ logs }) {
  if (!logs?.length) {
    return <p className="text-sm text-slate-500">No trace events recorded yet.</p>;
  }

  return (
    <div className="space-y-4">
      {logs.map((log) => (
        <div key={log.id} className="relative rounded-2xl border border-slate-200/80 bg-slate-50/80 p-4">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <div className="font-display text-lg text-ink">{log.step.replaceAll("_", " ")}</div>
            <div className="text-xs uppercase tracking-[0.18em] text-slate-500">
              {new Date(log.created_at).toLocaleString()}
            </div>
          </div>
          {log.tool_name ? (
            <div className="mb-2 text-sm font-medium text-accent">Tool: {log.tool_name}</div>
          ) : null}
          <div className="grid gap-3 md:grid-cols-2">
            <div>
              <div className="mb-1 text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
                Input
              </div>
              <pre className="overflow-x-auto rounded-xl bg-white p-3 text-xs text-slate-700">
                {JSON.stringify(log.input_data || {}, null, 2)}
              </pre>
            </div>
            <div>
              <div className="mb-1 text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
                Output
              </div>
              <pre className="overflow-x-auto rounded-xl bg-white p-3 text-xs text-slate-700">
                {JSON.stringify(log.output_data || {}, null, 2)}
              </pre>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
