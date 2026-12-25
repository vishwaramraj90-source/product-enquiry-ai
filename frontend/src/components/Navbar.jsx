import { useEffect, useRef, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { api, formatPrice } from "../lib/api";
import CustomerNotificationBell from "./CustomerNotificationBell";

const primaryLinks = [
  { to: "/", label: "Home", end: true },
  { to: "/platforms/all", label: "Platforms" },
  { to: "/search", label: "Search" },
  { to: "/categories", label: "Categories" },
  { to: "/compare", label: "Compare" },
  { to: "/deals", label: "Best Deals" },
  { to: "/trending", label: "Trending" },
  { to: "/assistant", label: "AI Assistant" },
  { to: "/price-history", label: "Price History" },
];

export default function Navbar({ showSearch = true }) {
  const { isUserAuthenticated, user, userLogout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [suggestions, setSuggestions] = useState([]);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const searchRef = useRef(null);
  const userMenuRef = useRef(null);

  useEffect(() => {
    const term = query.trim();
    if (!term || !showSearch) {
      setSuggestions([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const { data } = await api.get("/products/suggestions", {
          params: { q: term },
        });
        setSuggestions(data.suggestions || []);
      } catch {
        setSuggestions([]);
      }
    }, 200);
    return () => clearTimeout(timer);
  }, [query, showSearch]);

  useEffect(() => {
    function handleOutside(e) {
      if (searchRef.current && !searchRef.current.contains(e.target)) {
        setShowSuggestions(false);
      }
      if (userMenuRef.current && !userMenuRef.current.contains(e.target)) {
        setUserMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  function handleSearchSubmit(event) {
    event.preventDefault();
    setShowSuggestions(false);
    setMobileOpen(false);
    const q = query.trim();
    navigate(q ? `/search?q=${encodeURIComponent(q)}` : "/search");
  }

  async function handleUserLogout() {
    setUserMenuOpen(false);
    setMobileOpen(false);
    await userLogout();
    navigate("/", { replace: true });
  }

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <Link
          to="/"
          className="flex shrink-0 items-center gap-2 text-xl font-extrabold tracking-tight text-navy sm:text-2xl"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand to-indigo-600 text-sm font-black text-white shadow-soft">
            PP
          </span>
          <span>
            Price<span className="text-brand">Pilot</span> AI
          </span>
        </Link>

        {showSearch && (
          <div ref={searchRef} className="relative hidden flex-1 max-w-md lg:block">
            <form onSubmit={handleSearchSubmit} className="relative">
              <input
                type="search"
                value={query}
                onFocus={() => setShowSuggestions(true)}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setShowSuggestions(true);
                }}
                placeholder="Search products, brands, models..."
                aria-label="Global product search"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2 pl-4 pr-20 text-sm text-slate-900 transition focus:border-brand focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand/20"
              />
              <button
                type="submit"
                className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded-lg bg-brand px-3 py-1 text-xs font-semibold text-white hover:bg-violet-700"
              >
                Search
              </button>
            </form>

            {showSuggestions && suggestions.length > 0 && (
              <div className="absolute left-0 right-0 top-11 z-50 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl">
                {suggestions.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => {
                      setShowSuggestions(false);
                      setQuery("");
                      navigate(`/products/${s.id}`);
                    }}
                    className="flex w-full items-center justify-between gap-3 px-4 py-2.5 text-left text-sm hover:bg-violet-50"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-slate-900">{s.name}</p>
                      <p className="text-xs text-slate-500">
                        {s.brand ? `${s.brand} · ` : ""}{s.category}
                      </p>
                    </div>
                    <span className="shrink-0 font-bold text-brand">
                      {formatPrice(s.price)}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        <div className="hidden items-center gap-3 md:flex">
          <CustomerNotificationBell />

          {isUserAuthenticated ? (
            <div ref={userMenuRef} className="relative">
              <button
                type="button"
                onClick={() => setUserMenuOpen((v) => !v)}
                className="flex items-center gap-2 rounded-xl border border-violet-200 bg-violet-50 px-3 py-2 text-xs font-semibold text-brand hover:bg-violet-100"
              >
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-brand text-[10px] font-bold text-white">
                  {(user?.name || "U")[0].toUpperCase()}
                </span>
                <span className="max-w-[110px] truncate">{user?.name || "Account"}</span>
              </button>

              {userMenuOpen && (
                <div className="absolute right-0 top-11 z-50 w-52 overflow-hidden rounded-2xl border border-slate-200 bg-white py-1.5 shadow-xl">
                  <Link to="/dashboard" onClick={() => setUserMenuOpen(false)} className="block px-4 py-2 text-sm text-slate-700 hover:bg-violet-50">
                    Dashboard
                  </Link>
                  <Link to="/wishlist" onClick={() => setUserMenuOpen(false)} className="block px-4 py-2 text-sm text-slate-700 hover:bg-violet-50">
                    My Wishlist
                  </Link>
                  <Link to="/alerts" onClick={() => setUserMenuOpen(false)} className="block px-4 py-2 text-sm text-slate-700 hover:bg-violet-50">
                    Price Alerts
                  </Link>
                  <Link to="/recently-viewed" onClick={() => setUserMenuOpen(false)} className="block px-4 py-2 text-sm text-slate-700 hover:bg-violet-50">
                    Recently Viewed
                  </Link>
                  <Link to="/notifications" onClick={() => setUserMenuOpen(false)} className="block px-4 py-2 text-sm text-slate-700 hover:bg-violet-50">
                    Notification Centre
                  </Link>
                  <Link to="/profile" onClick={() => setUserMenuOpen(false)} className="block px-4 py-2 text-sm text-slate-700 hover:bg-violet-50">
                    My Profile
                  </Link>
                  <div className="my-1 border-t border-slate-100" />
                  <button
                    type="button"
                    onClick={handleUserLogout}
                    className="block w-full px-4 py-2 text-left text-sm font-semibold text-red-600 hover:bg-red-50"
                  >
                    Log out
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <Link to="/login" className="btn-secondary px-3 py-2 text-xs">
                Login
              </Link>
              <Link to="/register" className="btn-primary px-3 py-2 text-xs">
                Sign up
              </Link>
            </div>
          )}

          <Link
            to="/admin/login"
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 transition hover:border-brand/40 hover:text-brand"
          >
            Admin
          </Link>
        </div>

        <div className="flex items-center gap-2 md:hidden">
          <CustomerNotificationBell />
          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            aria-expanded={mobileOpen}
            aria-label="Toggle navigation menu"
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700"
          >
            {mobileOpen ? "Close" : "Menu"}
          </button>
        </div>
      </div>

      {/* Desktop secondary nav */}
      <nav className="hidden border-t border-slate-100 bg-white/80 md:block">
        <div className="mx-auto flex max-w-7xl items-center gap-1 overflow-x-auto px-4 py-2 sm:px-6">
          {primaryLinks.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  isActive
                    ? "bg-violet-50 text-brand"
                    : "text-slate-600 hover:bg-slate-50 hover:text-brand"
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
          <NavLink
            to="/about"
            className={({ isActive }) =>
              `whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                isActive ? "bg-violet-50 text-brand" : "text-slate-600 hover:bg-slate-50 hover:text-brand"
              }`
            }
          >
            About
          </NavLink>
          <NavLink
            to="/contact"
            className={({ isActive }) =>
              `whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                isActive ? "bg-violet-50 text-brand" : "text-slate-600 hover:bg-slate-50 hover:text-brand"
              }`
            }
          >
            Contact
          </NavLink>
        </div>
      </nav>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="border-t border-slate-100 bg-white px-4 py-4 md:hidden">
          {showSearch && (
            <form onSubmit={handleSearchSubmit} className="mb-3 flex gap-2">
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search products..."
                className="input flex-1"
              />
              <button type="submit" className="btn-primary px-3">
                Go
              </button>
            </form>
          )}
          <div className="grid grid-cols-2 gap-1.5">
            {primaryLinks.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className="rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-violet-50"
              >
                {item.label}
              </Link>
            ))}
            <Link to="/about" onClick={() => setMobileOpen(false)} className="rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-violet-50">
              About
            </Link>
            <Link to="/contact" onClick={() => setMobileOpen(false)} className="rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-violet-50">
              Contact
            </Link>
          </div>
          <div className="mt-3 border-t border-slate-100 pt-3">
            {isUserAuthenticated ? (
              <div className="grid grid-cols-2 gap-2">
                <Link to="/dashboard" onClick={() => setMobileOpen(false)} className="btn-secondary text-xs">
                  Dashboard
                </Link>
                <Link to="/wishlist" onClick={() => setMobileOpen(false)} className="btn-secondary text-xs">
                  Wishlist
                </Link>
                <Link to="/alerts" onClick={() => setMobileOpen(false)} className="btn-secondary text-xs">
                  Price Alerts
                </Link>
                <button type="button" onClick={handleUserLogout} className="btn-danger text-xs">
                  Log out
                </button>
              </div>
            ) : (
              <div className="flex gap-2">
                <Link to="/login" onClick={() => setMobileOpen(false)} className="btn-secondary flex-1 text-xs">
                  Login
                </Link>
                <Link to="/register" onClick={() => setMobileOpen(false)} className="btn-primary flex-1 text-xs">
                  Sign up
                </Link>
              </div>
            )}
            <Link
              to="/admin/login"
              onClick={() => setMobileOpen(false)}
              className="mt-2 block text-center text-xs font-semibold text-slate-500 hover:text-brand"
            >
              Admin Console
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}
