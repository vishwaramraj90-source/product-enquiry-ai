# PricePilot AI — API, Environment & Deployment Guide

## 1. Environment Variables (Never Commit Secrets)

### Backend (`backend/.env` and Render Environment)
- **Core / Security**:
  - `FLASK_ENV=production`
  - `SECRET_KEY`, `JWT_SECRET_KEY`, `JWT_EXPIRES_HOURS=8`
  - `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH` (generate via `python backend/scripts/create_admin_hash.py`)
  - `CORS_ORIGINS=https://product-enquiry-ai-one.vercel.app`
- **MongoDB Atlas**:
  - `MONGO_URI`, `MONGO_DB_NAME=product_enquiry_ai`
- **Cloudinary Media Storage**:
  - `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`, `CLOUDINARY_FOLDER=product-enquiry-ai`
- **Gemini AI**:
  - `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`
- **Email Delivery (Resend + SMTP)**:
  - `EMAIL_PROVIDER=auto` *(uses Resend on Render when `RESEND_API_KEY` is set; falls back cleanly)*
  - `RESEND_API_KEY`, `RESEND_FROM=PricePilot AI <onboarding@resend.dev>`
  - `ADMIN_EMAIL`
  - `SMTP_HOST` / `MAIL_SERVER`, `SMTP_PORT` / `MAIL_PORT`, `SMTP_USERNAME` / `MAIL_USERNAME`, `SMTP_PASSWORD` / `MAIL_PASSWORD`, `MAIL_DEFAULT_SENDER` / `MAIL_FROM`, `MAIL_USE_TLS=True`
- **Optional Shopping Platform Partner APIs** *(when absent, adapters serve clearly labeled `is_demo: true` estimates—never unauthorized scraping)*:
  - `AMAZON_PAAPI_KEY`, `AMAZON_PAAPI_SECRET`, `AMAZON_PARTNER_TAG`
  - `FLIPKART_AFFILIATE_ID`, `FLIPKART_AFFILIATE_TOKEN`
  - `MEESHO_PARTNER_API_KEY`, `MYNTRA_PARTNER_API_KEY`
- **Optional Background Alert Scheduler**:
  - `ENABLE_BACKGROUND_SCHEDULER=False`, `PRICE_ALERT_INTERVAL_SECONDS=300`

### Frontend (Vercel Environment)
- `VITE_API_BASE_URL=https://product-enquiry-ai.onrender.com/api`

---

## 2. REST API Endpoints

### Public & Comparison
- `GET /`, `GET /api/health`
- `GET /api/products` (`search`, `category`, `brand`, `min_price`, `max_price`, `min_rating`, `platform`, `sort`, `page`, `limit`)
- `GET /api/products/suggestions?q=...`
- `GET /api/products/<id>`
- `GET /api/products/<id>/compare?variant=...`
- `GET /api/products/<id>/price-history`
- `GET /api/compare?ids=id1,id2,...`
- `GET /api/categories`, `GET /api/deals?type=best|trending`, `GET /api/platforms`

### AI Modules
- `POST /api/assistant/chat`
- `GET /api/ai/recommendations?q=...&max_price=...&category=...`
- `POST /api/ai/sentiment`
- `GET /api/ai/trends/<product_id>`
- `POST /api/ai/compare`

### User Auth, Wishlist, Alerts & Notifications
- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`
- `GET /api/auth/me`, `PATCH /api/auth/profile`, `POST /api/auth/change-password`
- `GET /api/user/dashboard`, `GET /api/user/recently-viewed`, `POST /api/user/recently-viewed/<product_id>`
- `GET /api/wishlist`, `POST /api/wishlist`, `DELETE /api/wishlist/<product_id>`
- `GET /api/alerts`, `POST /api/alerts`, `PATCH /api/alerts/<id>`, `DELETE /api/alerts/<id>`
- `GET /api/customer/notifications`, `PATCH /api/customer/notifications/<id>/read`, `PATCH /api/customer/notifications/read-all`, `DELETE /api/customer/notifications/<id>`
- `POST /api/enquiries`, `GET /api/customer/enquiries`, `POST /api/customer/enquiries/<id>/messages`

### Admin Console (`Authorization: Bearer <admin_jwt>`)
- Products: `GET/POST /api/admin/products`, `GET/PUT/DELETE /api/admin/products/<id>`, `GET /api/admin/stats`
- Offers & Prices: `GET/POST /api/admin/products/<id>/offers`, `POST /api/admin/price-snapshots/run`, `POST /api/admin/alerts/check`
- Users & Platforms: `GET /api/admin/users`, `PATCH /api/admin/users/<id>`, `GET /api/admin/platforms`, `PATCH /api/admin/platforms/<slug>`, `POST /api/admin/platforms/<slug>/sync`
- Enquiries & Email: `GET /api/admin/enquiries`, `GET/PATCH/DELETE /api/admin/enquiries/<id>`, `POST /api/admin/enquiries/<id>/reply`, `POST /api/admin/enquiries/<id>/resend-email`, `GET /api/admin/email-status`, `POST /api/admin/email-status/test`
- Notifications & Ops: `GET /api/admin/notifications`, `PATCH /api/admin/notifications/<id>/read`, `PATCH /api/admin/notifications/read-all`, `DELETE /api/admin/notifications/<id>`, `GET /api/admin/analytics`, `GET /api/admin/integrations`, `GET/PUT /api/admin/settings`, `GET /api/admin/activity-logs`

---

## 3. Database Migration / Enrichment (Optional, Safe & Non-Destructive)

To populate baseline `price_history` snapshots and demo merchant offers for your existing 12 MongoDB products without modifying existing product records or image URLs:
```powershell
cd backend
python scripts/seed_pricepilot.py
```

---

## 4. Deployment Steps

1. Commit and push to `main`.
2. Deploy Render backend (`Root Directory: backend`, `Build: pip install -r requirements.txt`, `Start: gunicorn run:app`).
3. Deploy Vercel frontend (`Root Directory: frontend`, `Build: npm run build`, `VITE_API_BASE_URL=https://product-enquiry-ai.onrender.com/api`).
