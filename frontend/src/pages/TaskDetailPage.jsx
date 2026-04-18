import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { StatusBadge } from "../components/StatusBadge";
import { TraceTimeline } from "../components/TraceTimeline";
import { useAuth } from "../context/AuthContext";

export function TaskDetailPage() {
  const { taskId } = useParams();
  const { authenticatedRequest } = useAuth();
  const [task, setTask] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    const loadTask = async () => {
      try {
        const response = await authenticatedRequest(`/tasks/${taskId}`);
        if (!cancelled) {
          setTask(response);
        }
      } catch (taskError) {
        if (!cancelled) {
          setError(taskError.message);
        }
      }
    };

    loadTask();
    const interval = window.setInterval(loadTask, 4000);
    return () => {
      cancelled = true;
      window.clearInterval(interval);
    };
  }, [authenticatedRequest, taskId]);

  if (error) {
    return <div className="glass-panel p-6 text-rose-700">{error}</div>;
  }

  if (!task) {
    return <div className="glass-panel p-6 text-slate-500">Loading task trace...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <Link to="/" className="text-sm font-semibold text-accent">
            Back to dashboard
          </Link>
          <h1 className="mt-2 font-display text-4xl tracking-tight text-ink">Task Detail</h1>
        </div>
        <StatusBadge status={task.status} />
      </div>

      <section className="glass-panel p-6 md:p-8">
        <div className="grid gap-5 md:grid-cols-3">
          <div>
            <div className="text-xs uppercase tracking-[0.18em] text-slate-500">Command</div>
            <div className="mt-2 text-base text-ink">{task.command_preview}</div>
          </div>
          <div>
            <div className="text-xs uppercase tracking-[0.18em] text-slate-500">Worker</div>
            <div className="mt-2 text-base text-ink">{task.worker_id || "Pending"}</div>
          </div>
          <div>
            <div className="text-xs uppercase tracking-[0.18em] text-slate-500">Trace ID</div>
            <div className="mt-2 break-all text-sm text-slate-700">{task.trace_id || "Will appear after claim"}</div>
          </div>
        </div>
      </section>

      <section className="glass-panel p-6 md:p-8">
        <h2 className="section-title">Final Response</h2>
        <pre className="mt-4 overflow-x-auto rounded-3xl bg-slate-950 p-5 text-sm text-slate-100">
          {JSON.stringify(task.final_response || {}, null, 2)}
        </pre>
      </section>

      <section className="glass-panel p-6 md:p-8">
        <h2 className="section-title">Action Trace</h2>
        <p className="mb-5 mt-2 text-sm text-slate-600">
          Full lifecycle from intent recognition to tool execution and completion.
        </p>
        <TraceTimeline logs={task.action_logs} />
      </section>
    </div>
  );
}
