
import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import AdminNotificationBell from "./AdminNotificationBell";

const navItems = [
  { to: "/admin/dashboard", label: "Dashboard" },
  { to: "/admin/products", label: "Products" },
  { to: "/admin/products/add", label: "Add product" },
  { to: "/admin/prices", label: "Price Management" },
  { to: "/admin/platforms", label: "Platforms" },
  { to: "/admin/users", label: "Users" },
  { to: "/admin/enquiries", label: "Enquiries" },
  { to: "/admin/notifications", label: "Notifications" },
  { to: "/admin/analytics", label: "Analytics" },
  { to: "/admin/integrations", label: "API Status" },
  { to: "/admin/settings", label: "Settings" },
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
    <nav className="flex h-full flex-col bg-navy text-white">
      <div className="px-6 py-6">
        <p className="text-lg font-bold">PricePilot AI</p>
        <p className="text-xs text-slate-300">Admin console</p>
      </div>

      <ul className="flex-1 space-y-1 px-3">
        {navItems.map((item) => (
          <li key={item.to}>
            <NavLink
              to={item.to}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `block rounded-lg px-3 py-2 text-sm font-medium transition ${
                  isActive
                    ? "bg-brand text-white"
                    : "text-slate-200 hover:bg-white/10"
                }`
              }
            >
              {item.label}
            </NavLink>
          </li>
        ))}
      </ul>

      <div className="space-y-2 p-4">
        <NavLink
          to="/"
          onClick={() => setOpen(false)}
          className="block w-full rounded-lg border border-white/15 px-3 py-2 text-center text-sm font-medium text-slate-200 transition hover:bg-white/10"
        >
          View storefront
        </NavLink>
        <button
          type="button"
          onClick={handleLogout}
          disabled={loggingOut}
          className="w-full rounded-lg border border-white/20 px-3 py-2 text-sm font-medium hover:bg-white/10 disabled:opacity-60"
        >
          {loggingOut ? "Logging out..." : "Log out"}
        </button>
      </div>
    </nav>
  );

  return (
    <div className="min-h-screen bg-slate-100">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 hidden w-64 lg:block">
        {sidebar}
      </aside>

      {/* Mobile top bar */}
      <header className="sticky top-0 z-40 flex items-center justify-between bg-navy px-4 py-3 text-white lg:hidden">
        <p className="font-semibold">Product Enquiry AI</p>
        <div className="flex items-center gap-2">
          <AdminNotificationBell darkTrigger />
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-label="Toggle navigation"
            className="rounded-md px-3 py-1 text-sm font-medium hover:bg-white/10"
          >
            {open ? "Close" : "Menu"}
          </button>
        </div>
      </header>

      {/* Mobile navigation drawer */}
      {open && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/50 lg:hidden"
          onClick={() => setOpen(false)}
        >
          <aside
            className="h-full w-64 max-w-[80%]"
            onClick={(e) => e.stopPropagation()}
          >
            {sidebar}
          </aside>
        </div>
      )}

      <main className="lg:pl-64">
        {/* Desktop top header bar with notification bell */}
        <header className="sticky top-0 z-20 hidden items-center justify-between border-b border-slate-200 bg-white/95 px-6 py-3 backdrop-blur lg:flex">
          <p className="text-sm font-medium text-slate-500">
            Admin Management Console
          </p>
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
