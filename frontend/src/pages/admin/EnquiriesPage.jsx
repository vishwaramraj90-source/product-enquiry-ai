
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, errorMessage } from "../../lib/api";
import { exportEnquiries } from "../../lib/exportEnquiries";

const statuses = ["All", "New", "In Progress", "Resolved"];

export default function EnquiriesPage() {
  const [enquiries, setEnquiries] = useState([]);
  const [search, setSearch] = useState("");
  const [filterStatus, setFilterStatus] = useState("All");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [updatingId, setUpdatingId] = useState("");

  const loadEnquiries = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const response = await api.get("/admin/enquiries");
      setEnquiries(response.data.enquiries || []);
    } catch (err) {
      setError(errorMessage(err, "Unable to load enquiries."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadEnquiries();
  }, [loadEnquiries]);

  async function updateStatus(id, status) {
    setUpdatingId(id);
    setError("");

    try {
      const response = await api.patch(`/admin/enquiries/${id}`, {
        status,
      });

      setEnquiries((current) =>
        current.map((item) =>
          item.id === id ? response.data.enquiry : item
        )
      );
    } catch (err) {
      setError(errorMessage(err, "Unable to update enquiry status."));
    } finally {
      setUpdatingId("");
    }
  }

  function formatDate(value) {
    if (!value) return "-";

    return new Date(value).toLocaleString("en-IN", {
      dateStyle: "medium",
      timeStyle: "short",
    });
  }

  const counts = useMemo(
    () => ({
      total: enquiries.length,
      new: enquiries.filter((item) => item.status === "New").length,
      progress: enquiries.filter(
        (item) => item.status === "In Progress"
      ).length,
      resolved: enquiries.filter(
        (item) => item.status === "Resolved"
      ).length,
    }),
    [enquiries]
  );

  const filteredEnquiries = useMemo(() => {
    const term = search.trim().toLowerCase();

    return enquiries.filter((item) => {
      const matchesSearch =
        !term ||
        item.customer_name.toLowerCase().includes(term) ||
        item.email.toLowerCase().includes(term) ||
        item.product_name.toLowerCase().includes(term) ||
        item.phone.includes(term);

      const matchesStatus =
        filterStatus === "All" || item.status === filterStatus;

      return matchesSearch && matchesStatus;
    });
  }, [enquiries, search, filterStatus]);

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Customer Enquiries
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Search, filter, export and manage customer enquiries.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => exportEnquiries(enquiries)}
            disabled={enquiries.length === 0}
            className="btn-primary"
          >
            Download CSV
          </button>

          <button
            type="button"
            onClick={loadEnquiries}
            disabled={loading}
            className="btn-secondary"
          >
            {loading ? "Loading..." : "Refresh"}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="card">
          <p className="text-sm text-slate-500">Total enquiries</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            {counts.total}
          </p>
        </div>

        <div className="card">
          <p className="text-sm text-slate-500">New</p>
          <p className="mt-2 text-2xl font-bold text-blue-600">
            {counts.new}
          </p>
        </div>

        <div className="card">
          <p className="text-sm text-slate-500">In Progress</p>
          <p className="mt-2 text-2xl font-bold text-amber-600">
            {counts.progress}
          </p>
        </div>

        <div className="card">
          <p className="text-sm text-slate-500">Resolved</p>
          <p className="mt-2 text-2xl font-bold text-green-600">
            {counts.resolved}
          </p>
        </div>
      </div>

      <div className="card space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="enquiry-search" className="label">
              Search enquiries
            </label>
            <input
              id="enquiry-search"
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Customer, email, phone or product..."
              className="input"
            />
          </div>

          <div>
            <label htmlFor="status-filter" className="label">
              Filter by status
            </label>
            <select
              id="status-filter"
              value={filterStatus}
              onChange={(event) => setFilterStatus(event.target.value)}
              className="input"
            >
              {statuses.map((status) => (
                <option key={status} value={status}>
                  {status === "All" ? "All statuses" : status}
                </option>
              ))}
            </select>
          </div>
        </div>

        <p className="text-sm text-slate-500">
          Showing {filteredEnquiries.length} of {enquiries.length} enquiries
        </p>
      </div>

      {loading ? (
        <div className="card text-center text-slate-500">
          Loading enquiries...
        </div>
      ) : filteredEnquiries.length === 0 ? (
        <div className="card py-12 text-center">
          <h2 className="text-lg font-semibold text-slate-800">
            No matching enquiries
          </h2>
          <p className="mt-2 text-sm text-slate-500">
            Try changing your search or status filter.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {filteredEnquiries.map((item) => (
            <article key={item.id} className="card space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold text-slate-900">
                    {item.customer_name}
                  </h2>
                  <p className="text-sm text-slate-500">
                    {item.product_name}
                  </p>
                </div>

                <span className="rounded-full bg-violet-50 px-3 py-1 text-xs font-semibold text-violet-700">
                  {item.status}
                </span>
              </div>

              <div className="grid gap-3 text-sm sm:grid-cols-2">
                <div>
                  <p className="text-slate-500">Email</p>
                  <p className="break-all font-medium text-slate-800">
                    {item.email}
                  </p>
                </div>

                <div>
                  <p className="text-slate-500">Phone</p>
                  <p className="font-medium text-slate-800">
                    {item.phone}
                  </p>
                </div>

                <div className="sm:col-span-2">
                  <p className="text-slate-500">Customer message</p>
                  <p className="whitespace-pre-wrap text-slate-800">
                    {item.message}
                  </p>
                </div>

                <div>
                  <p className="text-slate-500">Submitted on</p>
                  <p className="text-slate-800">
                    {formatDate(item.created_at)}
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-3 border-t border-slate-100 pt-4">
                <label
                  htmlFor={`status-${item.id}`}
                  className="text-sm font-medium text-slate-700"
                >
                  Update status:
                </label>

                <select
                  id={`status-${item.id}`}
                  value={item.status}
                  disabled={updatingId === item.id}
                  onChange={(event) =>
                    updateStatus(item.id, event.target.value)
                  }
                  className="input max-w-xs"
                >
                  {statuses
                    .filter((status) => status !== "All")
                    .map((status) => (
                      <option key={status} value={status}>
                        {status}
                      </option>
                    ))}
                </select>

                {updatingId === item.id && (
                  <span className="text-xs text-slate-500">
                    Updating...
                  </span>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
