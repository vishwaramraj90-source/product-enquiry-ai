# PricePilot AI

**Find the Best Price. Shop Smarter with AI.**

An AI-powered shopping price comparison, price history tracking, wishlist & target price alert, and customer enquiry platform built with **React + Vite + Tailwind CSS**, **Python Flask**, **MongoDB Atlas**, **Cloudinary**, **Google Gemini AI**, and **Resend / SMTP**.

*(Upgraded from Product Enquiry AI while preserving 100% of existing products, enquiries, notifications, Cloudinary images, and admin authentication.)*

---

## Key Features

### Public Storefront (13 Pages)
- **Home (`/`)**: PricePilot AI hero, global product search with live suggestions, Amazon/Flipkart/Meesho/Myntra platform shortcuts, Trending Deals, Today's Best Prices, catalogue filtering, quick comparison tray, and floating AI Chatbot.
- **Product Search (`/search`)**: Search by name/brand/model, category/brand/price-range/rating/platform filters, sort by lowest price, highest price, popularity, or discount, and pagination.
- **Categories (`/categories`)**: Category directory with live tracked product counts.
- **Product Comparison (`/compare`)**: Side-by-side comparison (up to 4 products) with specs matrix, merchant offers, total landed price, and AI comparison summary.
- **Product Details (`/products/:id`)**: Cross-store offer table (merchant, variant, price, delivery, total price, Best Deal highlight, clearly labeled Demo Estimate badge when official partner keys aren't configured), Price History chart, AI review sentiment highlights, Wishlist toggle, Target Price Alert form, and Product Enquiry modal.
- **Trending Deals (`/trending`)** & **Best Deals (`/deals`)**: Curated rankings based on trending flags, ratings, and verified savings.
- **AI Shopping Assistant (`/assistant`)**: Natural-language shopping & budget recommendations grounded in real MongoDB catalog & offer records, with deterministic offline fallback.
- **Price History (`/price-history`)**: Historical snapshot viewer with minimum/maximum/previous recorded prices (never fabricated).
- **About (`/about`)**, **Contact (`/contact`)**, **Shopper Login (`/login`)**, and **Registration (`/register`)**.

### Authenticated Shopper Portal (6 Pages)
- **Dashboard (`/dashboard`)**, **My Wishlist (`/wishlist`)**, **Price Alerts (`/alerts`)**, **Recently Viewed (`/recently-viewed`)**, **My Profile (`/profile`)**, and **Notification Centre (`/notifications`)**.

### Admin Console (11 Pages)
- **Admin Login (`/admin/login`)**, **Dashboard (`/admin/dashboard`)**, **Products (`/admin/products`, `/add`, `/edit/:id`)**, **Price & Offer Management (`/admin/prices`)**, **Platform Management (`/admin/platforms`)**, **User Management (`/admin/users`)**, **Enquiries & Reply (`/admin/enquiries`)**, **Notifications (`/admin/notifications`)**, **Analytics & Activity Logs (`/admin/analytics`)**, **API Integration Status (`/admin/integrations`)**, and **System Settings (`/admin/settings`)**.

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
pytest -v

cd ..\frontend
npm run test:run
npm run build
```

See [docs/API_AND_DEPLOYMENT.md](docs/API_AND_DEPLOYMENT.md) for the complete API reference, environment variable guide, MongoDB setup, and Render/Vercel deployment instructions.
