import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import AdminNotificationBell from "./AdminNotificationBell";

const navGroups = [
  {
    label: "Overview",
    items: [
      { to: "/admin/dashboard", label: "Dashboard" },
      { to: "/admin/analytics", label: "Analytics" },
    ],
  },
  {
    label: "Catalog & Pricing",
    items: [
      { to: "/admin/products", label: "Products" },
      { to: "/admin/products/add", label: "Add product" },
      { to: "/admin/categories", label: "Categories" },
      { to: "/admin/prices", label: "Price Management" },
      { to: "/admin/platforms", label: "Platforms" },
    ],
  },
  {
    label: "Customers",
    items: [
      { to: "/admin/users", label: "Users" },
      { to: "/admin/enquiries", label: "Enquiries" },
      { to: "/admin/notifications", label: "Notifications" },
    ],
  },
  {
    label: "System",
    items: [
      { to: "/admin/integrations", label: "API Status" },
      { to: "/admin/settings", label: "Settings" },
    ],
  },
];

export default function AdminLayout() {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  async function handleLogout() {
    setLoggingOut(true);
    try {
      await logout();
      navigate("/admin/login", { replace: true });
    } finally {
      setLoggingOut(false);
    }
  }

  const sidebar = (
    <nav className="flex h-full flex-col bg-gradient-to-b from-[#130b33] via-navy to-[#0b1120] text-white">
      <div className="flex items-center gap-3 border-b border-white/10 px-5 py-5">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-brand to-indigo-500 text-sm font-black shadow-soft">
          PP
        </span>
        <div>
          <p className="text-base font-extrabold leading-tight">PricePilot AI</p>
          <p className="text-[11px] font-medium text-violet-200/80">Admin Console</p>
        </div>
      </div>

      <div className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {navGroups.map((group) => (
          <div key={group.label}>
            <p className="mb-1.5 px-3 text-[10px] font-bold uppercase tracking-[0.14em] text-slate-400">
              {group.label}
            </p>
            <ul className="space-y-1">
              {group.items.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    onClick={() => setOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center justify-between rounded-xl px-3 py-2 text-sm font-medium transition ${
                        isActive
                          ? "bg-gradient-to-r from-brand to-indigo-600 text-white shadow-sm"
                          : "text-slate-200/90 hover:bg-white/10 hover:text-white"
                      }`
                    }
                  >
                    <span>{item.label}</span>
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      <div className="space-y-2 border-t border-white/10 p-4">
        <NavLink
          to="/"
          onClick={() => setOpen(false)}
          className="block w-full rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-center text-sm font-medium text-slate-200 transition hover:bg-white/15"
        >
          View storefront
        </NavLink>
        <button
          type="button"
          onClick={handleLogout}
          disabled={loggingOut}
          className="w-full rounded-xl border border-white/20 px-3 py-2 text-sm font-medium transition hover:bg-white/10 disabled:opacity-60"
        >
          {loggingOut ? "Logging out..." : "Log out"}
        </button>
      </div>
    </nav>
  );

  return (
    <div className="min-h-screen bg-slate-100/90">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 hidden w-64 lg:block">
        {sidebar}
      </aside>

      {/* Mobile top bar */}
      <header className="sticky top-0 z-40 flex items-center justify-between bg-[#130b33] px-4 py-3 text-white shadow-sm lg:hidden">
        <p className="font-bold">PricePilot AI Admin</p>
        <div className="flex items-center gap-2">
          <AdminNotificationBell darkTrigger />
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-label="Toggle navigation"
            className="rounded-lg border border-white/15 px-3 py-1.5 text-xs font-semibold hover:bg-white/10"
          >
            {open ? "Close" : "Menu"}
          </button>
        </div>
      </header>

      {/* Mobile navigation drawer */}
      {open && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/50 backdrop-blur-xs lg:hidden"
          onClick={() => setOpen(false)}
        >
          <aside
            className="h-full w-64 max-w-[82%] shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            {sidebar}
          </aside>
        </div>
      )}

      <main className="lg:pl-64">
        {/* Desktop top header bar with notification bell */}
        <header className="sticky top-0 z-20 hidden items-center justify-between border-b border-slate-200 bg-white/95 px-6 py-3 backdrop-blur lg:flex">
          <div>
            <p className="text-sm font-semibold text-slate-800">Admin Management Console</p>
            <p className="text-[11px] text-slate-400">Catalog, platform sync, pricing &amp; customer enquiries</p>
          </div>
          <div className="flex items-center gap-3">
            <AdminNotificationBell />
          </div>
        </header>

        <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6 lg:py-8">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
