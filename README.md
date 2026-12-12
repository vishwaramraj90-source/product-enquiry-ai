# Product Enquiry AI

AI-powered product assistance and recommendation platform.

## Status

Core development completed.

- Customer storefront with product catalogue and category filters
- Admin authentication and protected dashboard
- Product management (add, edit, delete)
- Customer product enquiries and status tracking
- AI shopping assistant
- Admin and customer email notifications
- CSV enquiry export
- Responsive frontend
- Backend automated tests (44 passed)
- Frontend production build successful

## Tech Stack (Phase 1 versions)
| Layer    | Tool            | Version |
|----------|-----------------|---------|
| Frontend | React           | 18.3.1  |
| Frontend | Vite            | 5.4.2   |
| Frontend | Tailwind CSS    | 3.4.10  |
| Frontend | React Router    | 6.26.1  |
| Frontend | Axios           | 1.7.2   |
| Backend  | Python          | 3.11+   |
| Backend  | Flask           | 3.0.3   |
| Backend  | flask-cors      | 4.0.1   |
| Backend  | PyMongo         | 4.8.0   |
| Backend  | PyJWT           | 2.9.0   |
| Testing  | Pytest          | 8.3.2   |

## Folder Structure
```
product-enquiry-ai/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── config.py
│   │   ├── db.py
│   │   ├── products.py
│   │   ├── uploads.py
│   │   └── validation.py
│   ├── scripts/
│   │   └── create_admin_hash.py
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_auth.py
│   │   ├── test_health.py
│   │   └── test_products.py
│   ├── requirements.txt
│   └── run.py
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── index.css
│   │   └── main.jsx
│   ├── index.html
│   ├── package.json
│   ├── postcss.config.js
│   ├── tailwind.config.js
│   └── vite.config.js
├── docs/
├── .env.example
├── .gitignore
└── README.md
```

## Setup (Windows PowerShell)

### 1. Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy ..\.env.example .env
```

### 2. Create the admin account (one time)
```powershell
python scripts\create_admin_hash.py
```
Type a password of at least 12 characters. Copy the printed line into `backend\.env`, replacing the empty `ADMIN_PASSWORD_HASH=''`. Set `ADMIN_USERNAME` in the same file. Also set real `SECRET_KEY` and `JWT_SECRET_KEY` values, and your `MONGO_URI`.

There is no public registration page. The only admin account is the one defined in `.env`.

### 3. Run the backend
```powershell
python run.py
```
Health check: http://127.0.0.1:5000/api/health

### 4. Run the frontend (new terminal)
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 and go to http://localhost:5173/admin/login.

Notes:
- Uploaded images are saved in `backend/uploads/` by default (set `UPLOAD_FOLDER` to change it).
- Logging out revokes the token on the server, so it cannot be reused.
- Outside `FLASK_ENV=development`, the backend refuses to start if secrets are still the placeholders or no admin is configured.

## Tests
```powershell
cd backend
pytest
```
The tests use an in-memory MongoDB stand-in, so they never touch your real database.
