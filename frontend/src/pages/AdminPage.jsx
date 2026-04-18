import { useEffect, useState } from "react";

import { useAuth } from "../context/AuthContext";

function StatCard({ label, value }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5">
      <div className="text-xs uppercase tracking-[0.2em] text-slate-500">{label}</div>
      <div className="mt-3 font-display text-4xl text-ink">{value}</div>
    </div>
  );
}

export function AdminPage() {
  const { user, authenticatedRequest } = useAuth();
  const [overview, setOverview] = useState(null);
  const [users, setUsers] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (user?.role !== "admin") {
      return;
    }

    const loadAdminData = async () => {
      try {
        const [overviewResponse, userResponse, taskResponse] = await Promise.all([
          authenticatedRequest("/admin/overview"),
          authenticatedRequest("/admin/users"),
          authenticatedRequest("/admin/tasks"),
        ]);
        setOverview(overviewResponse);
        setUsers(userResponse);
        setTasks(taskResponse);
      } catch (adminError) {
        setError(adminError.message);
      }
    };

    loadAdminData();
  }, [authenticatedRequest, user]);

  if (user?.role !== "admin") {
    return (
      <div className="glass-panel p-6 text-slate-600">
        Admin access is restricted to the `Admin` role. Sign in with the bootstrapped admin account to view system-wide data.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="section-title">Admin Control Plane</h1>
        <p className="mt-2 text-sm text-slate-600">
          RBAC-protected view of users, queue throughput, and system-wide workflow execution.
        </p>
      </div>

      {error ? <div className="glass-panel p-4 text-rose-700">{error}</div> : null}

      {overview ? (
        <div className="grid gap-4 md:grid-cols-3 xl:grid-cols-6">
          <StatCard label="Users" value={overview.total_users} />
          <StatCard label="Admins" value={overview.total_admins} />
          <StatCard label="Tasks" value={overview.total_tasks} />
          <StatCard label="Queued" value={overview.queued_tasks} />
          <StatCard label="Running" value={overview.processing_tasks} />
          <StatCard label="Failed" value={overview.failed_tasks} />
        </div>
      ) : null}

      <section className="glass-panel p-6 md:p-8">
        <h2 className="section-title">Users</h2>
        <div className="mt-5 overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead className="text-slate-500">
              <tr>
                <th className="pb-3">Masked Email</th>
                <th className="pb-3">Role</th>
                <th className="pb-3">Tasks</th>
                <th className="pb-3">Last Login</th>
              </tr>
            </thead>
            <tbody>
              {users.map((entry) => (
                <tr key={entry.id} className="border-t border-slate-100">
                  <td className="py-3">{entry.masked_email}</td>
                  <td className="py-3 capitalize">{entry.role.replaceAll("_", " ")}</td>
                  <td className="py-3">{entry.total_tasks}</td>
                  <td className="py-3">{entry.last_login_at ? new Date(entry.last_login_at).toLocaleString() : "Never"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="glass-panel p-6 md:p-8">
        <h2 className="section-title">All Tasks</h2>
        <div className="mt-5 overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead className="text-slate-500">
              <tr>
                <th className="pb-3">Task</th>
                <th className="pb-3">User</th>
                <th className="pb-3">Status</th>
                <th className="pb-3">Worker</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((entry) => (
                <tr key={entry.id} className="border-t border-slate-100">
                  <td className="py-3">{entry.command_preview}</td>
                  <td className="py-3 font-mono text-xs text-slate-500">{entry.user_id.slice(0, 8)}...</td>
                  <td className="py-3 capitalize">{entry.status}</td>
                  <td className="py-3">{entry.worker_id || "Pending"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
