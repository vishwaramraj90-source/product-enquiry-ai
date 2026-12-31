# PricePilot AI

**Find the Best Price. Shop Smarter with AI.**

An AI-powered shopping price comparison, price history tracking, wishlist & target price alert, and customer enquiry platform built with **React + Vite + Tailwind CSS**, **Python Flask**, **MongoDB Atlas**, **Cloudinary**, **Google Gemini AI**, and **Resend / SMTP**.

*(Upgraded from Product Enquiry AI while preserving 100% of existing products, enquiries, notifications, Cloudinary images, and admin authentication.)*

---

## Key Features

### Public Storefront
- **Home (`/`)**: PricePilot AI hero, global product search with live suggestions, Amazon/Flipkart/Meesho/Myntra platform shortcuts, Shop by Category strip, Trending Deals, Today's Best Prices, catalogue filtering, quick comparison tray, and floating AI Chatbot.
- **Platform Storefronts (`/platforms/:platformSlug`)**: Dedicated views per marketplace with dynamic platform categories and strict offer filtering.
- **Product Search (`/search`)**: Search by name/brand/model, category/brand/price-range/rating/platform filters, collapsible mobile filters, active filter chips, sorting, and pagination.
- **Categories (`/categories`)**: Category directory with live tracked product counts.
- **Product Comparison (`/compare`)**: Side-by-side comparison (up to 4 products) with **Differences Only** toggle, savings vs highest offer highlights, mobile-friendly comparison cards, specs matrix, total landed price, and AI comparison summary.
- **Product Details (`/products/:id`)**: Cross-store offer table (desktop) & cards (mobile) with merchant, variant, price, delivery, total price, Best Deal highlight, clearly labeled `Demo Estimate` / `Official API` badges, Price History chart, AI review sentiment highlights, Wishlist toggle, variant-aware Target Price Alert form (`#price-alert`), and Product Enquiry modal.
- **Trending Deals (`/trending`)** & **Best Deals (`/deals`)**: Curated rankings based on trending flags, ratings, and verified savings.
- **AI Shopping Assistant (`/assistant`)** & **Floating Chatbot**: Natural-language shopping & budget recommendations grounded in real MongoDB catalog & offer records, with Gemini model fallback and deterministic offline fallback.
- **Price History (`/price-history`)**: Historical snapshot viewer with minimum/maximum/previous recorded prices (never fabricated).
- **About (`/about`)**, **Contact (`/contact`)**, **Shopper Login (`/login`)**, **Registration (`/register`)**, **Forgot Password (`/forgot-password`)**, and **Reset Password (`/reset-password`)**.

### Authenticated Shopper Portal
- **Dashboard (`/dashboard`)**, **My Wishlist (`/wishlist`)** with quick Set Alert, **Price Alerts (`/alerts`)** with inline edit & target recalculation across products/variants, **Recently Viewed (`/recently-viewed`)**, **My Profile (`/profile`)**, and **Notification Centre (`/notifications`)** with All/Unread filters.

### Admin Console
- **Admin Login (`/admin/login`)**, **Dashboard (`/admin/dashboard`)**, **Products (`/admin/products`, `/add`, `/edit/:id`)** with dynamic categories & structured specifications editor, **Categories (`/admin/categories`)** with custom category creation & platform assignment, **Price & Offer Management (`/admin/prices`)**, **Platform Management (`/admin/platforms`)** with editable category scopes, **User Management (`/admin/users`)**, **Enquiries & Reply (`/admin/enquiries`)**, **Notifications (`/admin/notifications`)**, **Analytics & Activity Logs (`/admin/analytics`)**, **API Integration Status (`/admin/integrations`)**, and **System Settings (`/admin/settings`)**.

---

## Local Setup (Windows PowerShell)

### 1. Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Configure backend/.env (see docs/API_AND_DEPLOYMENT.md for variable names)
python run.py
```

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```

### 3. Tests & Production Build
```powershell
cd backend
py -m pytest -v

cd ..\frontend
npm run test:run
npm run build
```

See [docs/API_AND_DEPLOYMENT.md](docs/API_AND_DEPLOYMENT.md) for the complete API reference, environment variable guide, MongoDB setup, and Render/Vercel deployment checklist.
