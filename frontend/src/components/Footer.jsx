import { Link } from "react-router-dom";

export default function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-navy text-slate-300">
      <div className="mx-auto grid max-w-7xl gap-8 px-5 py-12 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <p className="text-lg font-extrabold text-white">
            Price<span className="text-violet-400">Pilot</span> AI
          </p>
          <p className="mt-2 text-xs font-medium text-violet-300">
            Find the Best Price. Shop Smarter with AI.
          </p>
          <p className="mt-3 text-xs leading-5 text-slate-400">
            Compare prices across Amazon, Flipkart, Meesho, and Myntra, monitor price history, set target price alerts, and shop smarter with Gemini AI.
          </p>
        </div>

        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-white">Discover</p>
          <ul className="mt-3 space-y-2 text-xs">
            <li><Link to="/search" className="hover:text-white">Product Search</Link></li>
            <li><Link to="/categories" className="hover:text-white">Categories</Link></li>
            <li><Link to="/compare" className="hover:text-white">Compare Products</Link></li>
            <li><Link to="/trending" className="hover:text-white">Trending Deals</Link></li>
            <li><Link to="/deals" className="hover:text-white">Best Deals</Link></li>
          </ul>
        </div>

        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-white">Smart Tools</p>
          <ul className="mt-3 space-y-2 text-xs">
            <li><Link to="/assistant" className="hover:text-white">AI Shopping Assistant</Link></li>
            <li><Link to="/price-history" className="hover:text-white">Price History Tracker</Link></li>
            <li><Link to="/wishlist" className="hover:text-white">My Wishlist</Link></li>
            <li><Link to="/alerts" className="hover:text-white">Price Drop Alerts</Link></li>
            <li><Link to="/dashboard" className="hover:text-white">Shopper Dashboard</Link></li>
          </ul>
        </div>

        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-white">Platform & Support</p>
          <ul className="mt-3 space-y-2 text-xs">
            <li><Link to="/about" className="hover:text-white">About PricePilot AI</Link></li>
            <li><Link to="/contact" className="hover:text-white">Contact & Enquiries</Link></li>
            <li><Link to="/login" className="hover:text-white">Shopper Login</Link></li>
            <li><Link to="/register" className="hover:text-white">Create Account</Link></li>
            <li><Link to="/admin/login" className="hover:text-white">Admin Console</Link></li>
          </ul>
        </div>
      </div>

      <div className="border-t border-white/10 px-5 py-4 text-center text-xs text-slate-400">
        © {new Date().getFullYear()} PricePilot AI. Partner offers without active API credentials are clearly labeled as demo catalog estimates.
      </div>
    </footer>
  );
}
