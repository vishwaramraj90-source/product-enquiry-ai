# PricePilot AI — API, Environment & Deployment Guide

## 1. Environment Variables (Never Commit Secrets)

### Backend (`backend/.env` and Render Environment)
- **Core / Security**:
  - `FLASK_ENV=production`
  - `FLASK_DEBUG=false` *(optional; defaults to `false`)*
  - `SECRET_KEY`, `JWT_SECRET_KEY`, `JWT_EXPIRES_HOURS=8`
  - `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH` (generate via `python backend/scripts/create_admin_hash.py`)
  - `CORS_ORIGINS=https://product-enquiry-ai-one.vercel.app`
  - `FRONTEND_URL=https://product-enquiry-ai-one.vercel.app` *(used in password reset email links; defaults to first `CORS_ORIGINS` entry)*
  - `PASSWORD_RESET_EXPIRES_MINUTES=30` *(optional; default `30`)*
  - `RATE_LIMIT_ENABLED=true`
- **MongoDB Atlas**:
  - `MONGO_URI`, `MONGO_DB_NAME=product_enquiry_ai`
- **Cloudinary Media Storage**:
  - `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`, `CLOUDINARY_FOLDER=product-enquiry-ai`
- **Gemini AI**:
  - `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`
  - `GEMINI_FALLBACK_MODELS=gemini-flash-latest` *(comma-separated optional backup models)*
- **Email Delivery (Resend + SMTP)**:
  - `EMAIL_PROVIDER=auto` *(uses Resend on Render when `RESEND_API_KEY` is set; falls back cleanly)*
  - `RESEND_API_KEY`, `RESEND_FROM=PricePilot AI <onboarding@resend.dev>`
  - `ADMIN_EMAIL`
  - `SMTP_HOST` / `MAIL_SERVER`, `SMTP_PORT` / `MAIL_PORT`, `SMTP_USERNAME` / `MAIL_USERNAME`, `SMTP_PASSWORD` / `MAIL_PASSWORD`, `MAIL_DEFAULT_SENDER` / `MAIL_FROM`, `MAIL_USE_TLS=True`
- **Optional Shopping Platform Partner / Affiliate APIs** *(when absent, adapters serve clearly labeled `Demo Estimate` offers — never unauthorized scraping)*:
  - `AMAZON_PAAPI_KEY`, `AMAZON_PAAPI_SECRET`, `AMAZON_PARTNER_TAG`, `AMAZON_PAAPI_HOST=webservices.amazon.in`, `AMAZON_PAAPI_REGION=eu-west-1`
  - `FLIPKART_AFFILIATE_ID`, `FLIPKART_AFFILIATE_TOKEN`
  - `MEESHO_PARTNER_API_KEY`, `MEESHO_PARTNER_API_URL` *(endpoint required for live calls)*
  - `MYNTRA_PARTNER_API_KEY`, `MYNTRA_PARTNER_API_URL` *(endpoint required for live calls)*
  - `PLATFORM_API_TIMEOUT_SECONDS=6`, `PLATFORM_API_MAX_RETRIES=2`, `PLATFORM_CACHE_TTL_SECONDS=300`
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
- `POST /api/auth/forgot-password`, `POST /api/auth/reset-password`
- `GET /api/auth/me`, `PATCH /api/auth/profile`, `POST /api/auth/change-password`
- `GET /api/user/dashboard`, `GET /api/user/recently-viewed`, `POST /api/user/recently-viewed/<product_id>`
- `GET /api/wishlist`, `POST /api/wishlist`, `DELETE /api/wishlist/<product_id>`
- `GET /api/alerts`, `POST /api/alerts`, `PATCH /api/alerts/<id>` *(supports `product_id`, `variant_key`, `target_price`, `status` with automatic recalculation)*, `DELETE /api/alerts/<id>`
- `GET /api/customer/notifications`, `PATCH /api/customer/notifications/<id>/read`, `PATCH /api/customer/notifications/read-all`, `DELETE /api/customer/notifications/<id>`
- `POST /api/enquiries`, `GET /api/customer/enquiries`, `POST /api/customer/enquiries/<id>/messages`

### Admin Console (`Authorization: Bearer <admin_jwt>`)
- Products & Categories: `GET/POST /api/admin/products`, `GET/PUT/DELETE /api/admin/products/<id>`, `GET /api/admin/stats`, `GET/POST /api/admin/categories`
- Offers & Prices: `GET/POST /api/admin/products/<id>/offers`, `POST /api/admin/price-snapshots/run`, `POST /api/admin/alerts/check`
- Users & Platforms: `GET /api/admin/users`, `PATCH /api/admin/users/<id>`, `GET /api/admin/platforms`, `PATCH /api/admin/platforms/<slug>` *(supports `is_enabled` and `categories`)*, `POST /api/admin/platforms/<slug>/sync`
- Enquiries & Email: `GET /api/admin/enquiries`, `GET/PATCH/DELETE /api/admin/enquiries/<id>`, `POST /api/admin/enquiries/<id>/reply`, `POST /api/admin/enquiries/<id>/resend-email`, `GET /api/admin/email-status`, `POST /api/admin/email-status/test`
- Notifications & Ops: `GET /api/admin/notifications`, `PATCH /api/admin/notifications/<id>/read`, `PATCH /api/admin/notifications/read-all`, `DELETE /api/admin/notifications/<id>`, `GET /api/admin/analytics`, `GET /api/admin/integrations`, `GET/PUT /api/admin/settings`, `GET /api/admin/activity-logs`

---

## 3. Database Indexes & Non-Destructive Preservation
- Existing MongoDB records are preserved untouched.
- Startup creates additive indexes including `password_resets` (`token_hash` unique, TTL on `expires_at`, `(user_id, used)`).

---

## 4. Deployment Checklist (Render & Vercel)

### Render (Backend)
1. Root Directory: `backend`
2. Build Command: `pip install -r requirements.txt`
3. Start Command: `gunicorn run:app`
4. Set required secrets (`MONGO_URI`, `SECRET_KEY`, `JWT_SECRET_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`, `CORS_ORIGINS`, `FRONTEND_URL`, `GEMINI_API_KEY`, `RESEND_API_KEY`, `ADMIN_EMAIL`, `CLOUDINARY_*`).
5. Optional: configure `AMAZON_PAAPI_*`, `FLIPKART_AFFILIATE_*`, `MEESHO_PARTNER_*`, `MYNTRA_PARTNER_*` to switch individual platforms from `Demo Estimate` to `Official API`.
6. Verify `GET /api/health` returns `{"status":"ok","service":"pricepilot-ai"}` and security headers are present.

### Vercel (Frontend)
1. Root Directory: `frontend`
2. Build Command: `npm run build`
3. Output Directory: `dist`
4. Set `VITE_API_BASE_URL=https://<your-render-service>.onrender.com/api`.
5. Confirm `vercel.json` SPA rewrites handle direct navigation to `/forgot-password`, `/reset-password`, `/compare`, `/admin/categories`, and `/products/:id`.
6. Verify login, forgot/reset password, search, comparison, wishlist, alerts, AI assistant, and admin console against production API.
