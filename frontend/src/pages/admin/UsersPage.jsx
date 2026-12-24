import { useEffect, useState } from "react";
import Alert from "../../components/Alert";
import { api, errorMessage } from "../../lib/api";

export default function UsersPage() {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    api
      .get("/admin/users")
      .then((res) => setUsers(res.data.users || []))
      .catch((err) => setError(errorMessage(err, "Unable to load users.")))
      .finally(() => setLoading(false));
  }, []);

  async function toggleStatus(u) {
    const nextStatus = u.status === "active" ? "suspended" : "active";
    try {
      const { data } = await api.patch(`/admin/users/${u.user_id}`, { status: nextStatus });
      setUsers((prev) => prev.map((x) => (x.user_id === u.user_id ? { ...x, ...data.user } : x)));
      setSuccess(`Updated ${u.email} to ${nextStatus}.`);
    } catch (err) {
      setError(errorMessage(err, "Could not update user."));
    }
  }

  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">User Management</h1>
        <p className="text-sm text-slate-500">Manage registered PricePilot AI shopper accounts.</p>
      </div>

      <Alert type="error" message={error} onClose={() => setError("")} />
      <Alert type="success" message={success} onClose={() => setSuccess("")} />

      <div className="card overflow-hidden p-0">
        {loading ? (
          <p className="p-6 text-sm text-slate-500">Loading users...</p>
        ) : users.length === 0 ? (
          <p className="p-6 text-sm text-slate-500">No registered shopper users yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Email</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.user_id}>
                    <td className="px-4 py-3 font-semibold text-slate-900">{u.name}</td>
                    <td className="px-4 py-3 text-slate-600">{u.email}</td>
                    <td className="px-4 py-3 text-xs uppercase text-slate-500">{u.role}</td>
                    <td className="px-4 py-3">
                      <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${u.status === "active" ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"}`}>
                        {u.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => toggleStatus(u)}
                        className="text-xs font-semibold text-brand hover:underline"
                      >
                        {u.status === "active" ? "Suspend" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
