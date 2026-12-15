# CaterPro

CaterPro is a catering menu and event-booking application. Customers browse a menu, request a meal for a wedding, office, birthday, house party, or festival, and follow the booking until the kitchen completes it.

## Project status

Development

## Main components

- Frontend
- Backend
- Database
- Authentication
- Menu catalog
- Event bookings
- Kitchen dashboard

## Run locally

Customer app: [http://localhost:5173](http://localhost:5173)

Sign in: [http://localhost:5173/login](http://localhost:5173/login)

Menu: [http://localhost:5173/catalog](http://localhost:5173/catalog)

Book an event: [http://localhost:5173/book](http://localhost:5173/book)

Kitchen: [http://localhost:5173/staff](http://localhost:5173/staff)

Menu admin: [http://localhost:5173/staff/catalog](http://localhost:5173/staff/catalog)

API docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

From the repository root:

```bash
cd backend
python -m venv .venv
. .venv/bin/pip install -r requirements.txt
. .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```bash
cd frontend
npm install
npm run dev
```

On Windows, use `.\.venv\Scripts\pip` and `.\.venv\Scripts\uvicorn` in place of the `bin` paths.

The Vite dev server proxies `/api` to `http://127.0.0.1:8000`. A production build is served by the same Uvicorn process from `frontend/dist`.

Sign in with a username or a mobile number. The account's role opens the customer pages or the kitchen. Customers create their own account from the sign-in page.

```bash
cd backend
.\.venv\Scripts\python.exe create_admin.py
```

That writes username `admin`, role `admin`, and a bcrypt hash of `qwerty12345`.

Shop sign-in phones and passwords for this machine live in `.env.example` (`AUTH_ADMIN_*`, `AUTH_STAFF_*`, `AUTH_CUSTOMER_*`, `AUTH_SUPERADMIN_*`). Copy that file to `.env` only when you want different values. The superadmin login id is `superadmin`.

Local demo passwords:

| Door | Phone or login | Password |
| --- | --- | --- |
| Admin | 9800000001 | CaterPro-Admin |
| Staff, on the Admin door | 9800000002 | CaterPro-Staff |
| Customer | 9800000003 | CaterPro-Customer |
| Superadmin API | superadmin | CaterPro-Superadmin |

## Checks

```bash
cd backend && python -m pytest
cd frontend && npm test && npm run build
```

`npm test` runs Vitest. Login and register are rate limited (`AUTH_RATE_LIMIT`, `AUTH_RATE_WINDOW_SECONDS` in `.env.example`). A full window returns `429` and `Retry-After`.

The public process is one instance because the database is a SQLite file on the Render disk. Back it up off the host with `sqlite3 /data/caterpro.db ".backup /tmp/caterpro-backup.db"`. A second instance needs PostgreSQL in `DATABASE_URL` instead of that file. See `docs/architecture.md`.

## Deploy

Public hosting is one Render web service. See `render.yaml`. The service is not created from this repository automatically. Before the first production boot, set `AUTH_ADMIN_PASSWORD` and `AUTH_SUPERADMIN_PASSWORD` to values that are not the demo passwords. `CATERPRO_ENV=production` does not create the staff or demo customer logins, and it refuses to start while a missing or stored superadmin or admin password is still a demo or blank value unless `ALLOW_DEFAULT_PASSWORDS=true`.
