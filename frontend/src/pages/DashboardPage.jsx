import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";

export function DashboardPage() {
  const { authenticatedRequest } = useAuth();
  const [command, setCommand] = useState("");
  const [tasks, setTasks] = useState([]);
  const [uploadedFile, setUploadedFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  async function loadTasks() {
    try {
      const taskList = await authenticatedRequest("/tasks");
      setTasks(taskList);
    } catch (taskError) {
      setError(taskError.message);
    }
  }

  useEffect(() => {
    loadTasks();
    const interval = window.setInterval(loadTasks, 4000);
    return () => window.clearInterval(interval);
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      await authenticatedRequest("/tasks", {
        method: "POST",
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: { command },
      });
      setCommand("");
      await loadTasks();
    } catch (submitError) {
      setError(submitError.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleUpload(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError("");

    try {
      const formData = new FormData();
      formData.append("file", file);
      const response = await authenticatedRequest("/files/upload-csv", {
        method: "POST",
        body: formData,
        isFormData: true,
      });
      setUploadedFile(response);
      setCommand(
        `Analyze the CSV at ${response.stored_path} and provide top trends, outliers, and recommended next actions.`,
      );
    } catch (uploadError) {
      setError(uploadError.message);
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
      <section className="glass-panel p-6 md:p-8">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="section-title">Create Workflow</h2>
            <p className="mt-2 text-sm text-slate-600">
              Try prompts like “Analyze this CSV and email the highlights” or “Schedule a client sync tomorrow at 11am”.
            </p>
          </div>
          <label className="cursor-pointer rounded-full bg-mist px-4 py-2 text-sm font-semibold text-accent">
            {uploading ? "Uploading..." : "Upload CSV"}
            <input type="file" accept=".csv" className="hidden" onChange={handleUpload} />
          </label>
        </div>

        {uploadedFile ? (
          <div className="mb-4 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
            Uploaded <strong>{uploadedFile.filename}</strong> to shared path <code>{uploadedFile.stored_path}</code>
          </div>
        ) : null}

        {error ? <div className="mb-4 rounded-2xl bg-rose-50 p-4 text-sm text-rose-700">{error}</div> : null}

        <form className="space-y-4" onSubmit={handleSubmit}>
          <textarea
            value={command}
            onChange={(event) => setCommand(event.target.value)}
            rows={8}
            placeholder="Describe the workflow you want the agent to execute..."
            className="w-full rounded-3xl border border-slate-200 bg-white px-5 py-4 text-base outline-none focus:border-accent"
          />
          <div className="flex flex-wrap gap-3">
            {[
              "Analyze the CSV and send the top 5 trends to ops@example.com",
              "Schedule a design review meeting tomorrow at 3 PM IST",
              "Summarize today's reports and email them to founder@example.com",
            ].map((sample) => (
              <button
                key={sample}
                type="button"
                onClick={() => setCommand(sample)}
                className="rounded-full bg-white px-4 py-2 text-sm font-medium text-slate-600 shadow-sm"
              >
                {sample}
              </button>
            ))}
          </div>
          <button
            type="submit"
            disabled={loading || !command.trim()}
            className="rounded-2xl bg-ink px-5 py-3 font-semibold text-white"
          >
            {loading ? "Submitting..." : "Run workflow"}
          </button>
        </form>
      </section>

      <section className="glass-panel p-6 md:p-8">
        <div className="mb-5 flex items-center justify-between">
          <div>
            <h2 className="section-title">Task History</h2>
            <p className="mt-2 text-sm text-slate-600">Every task remains traceable across backend and worker execution.</p>
          </div>
          <button type="button" onClick={loadTasks} className="rounded-full bg-white px-4 py-2 text-sm font-semibold text-slate-600">
            Refresh
          </button>
        </div>

        <div className="space-y-4">
          {tasks.map((task) => (
            <Link
              key={task.id}
              to={`/tasks/${task.id}`}
              className="block rounded-3xl border border-slate-200 bg-white p-5 transition hover:-translate-y-0.5 hover:shadow-md"
            >
              <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
                <StatusBadge status={task.status} />
                <div className="text-xs uppercase tracking-[0.18em] text-slate-400">
                  {new Date(task.created_at).toLocaleString()}
                </div>
              </div>
              <div className="font-medium text-ink">{task.command_preview}</div>
              <div className="mt-3 flex flex-wrap gap-3 text-sm text-slate-500">
                <span>Worker: {task.worker_id || "Pending"}</span>
                <span>Tool: {task.current_tool || "Intent routing"}</span>
              </div>
              {task.result_preview ? (
                <p className="mt-3 text-sm leading-6 text-slate-600">{task.result_preview}</p>
              ) : null}
            </Link>
          ))}
          {!tasks.length ? <p className="text-sm text-slate-500">No workflows submitted yet.</p> : null}
        </div>
      </section>
    </div>
  );
}
