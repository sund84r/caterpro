# Architecture

## 1. Overview

CaterPro is a full-stack catering application with a clear separation between the user interface, API, business logic, and persistence layers. The layering follows the same shape as a small shop system: the React client talks to FastAPI, FastAPI routes call service functions, and those functions use SQLAlchemy.

The project uses a monorepo:

- `frontend/` — React + TypeScript user interface
- `backend/` — Python + FastAPI API and business logic
- `backend/tests/` — automated API tests
- `docs/` — architecture and technical decisions

The database is SQLite. SQLAlchemy is the abstraction, so a later move to PostgreSQL does not require a new application shape.

## 2. Technology stack

### Frontend (`frontend/package.json`)

Dependencies:

- `react` ^18.3.1 and `react-dom` ^18.3.1
- `react-router-dom` ^6.30.0
- `@tanstack/react-query` ^5.67.2
- `react-hook-form` ^7.54.2, `@hookform/resolvers` ^3.10.0, and `zod` ^3.24.2
- `lucide-react` ^0.468.0

Dev dependencies:

- `typescript` ^5.7.3
- `vite` ^5.4.14 and `@vitejs/plugin-react` ^4.3.4
- `tailwindcss` ^3.4.17, `postcss` ^8.5.3, and `autoprefixer` ^10.4.20
- `vitest` ^2.1.8, `jsdom` ^25.0.1, `@testing-library/react` ^16.1.0, and `@testing-library/jest-dom` ^6.6.3
- `@types/react` ^18.3.18 and `@types/react-dom` ^18.3.5

Page components load with `React.lazy` and `Suspense`. The dev server listens on port 5173 and proxies `/api` to `http://127.0.0.1:8000`.

### Backend (`backend/requirements.txt`)

- `fastapi` 0.115.6
- `uvicorn` 0.34.0
- `sqlalchemy` 2.0.40
- `alembic` 1.14.1
- `pydantic` 2.10.6 and `pydantic-settings` 2.8.1
- `httpx` 0.28.1
- `pytest` 8.3.5

Password hashing uses `hashlib.scrypt` for accounts the app creates. `bcrypt` 5.1.0 hashes the admin user from `create_admin.py`. Login checks either hash.

### Database

- SQLite for development and for the single-instance Render deploy
- SQLAlchemy ORM
- Alembic migrations, starting at `20261213_0001`

## 3. High-level architecture

```text
                         CaterPro
                            |
                  +---------v---------+
                  | React + TypeScript|
                  |     Frontend      |
                  +---------+---------+
                            |
                       REST / JSON
                            |
                  +---------v---------+
                  |      FastAPI      |
                  |     API layer     |
                  +---------+---------+
                            |
                  +---------v---------+
                  |   Service layer   |
                  |  auth, catalog,   |
                  |     bookings      |
                  +---------+---------+
                            |
                  +---------v---------+
                  |     SQLAlchemy    |
                  +---------+---------+
                            |
                  +---------v---------+
                  |      SQLite       |
                  +-------------------+
```

The menu is categories and dishes. A booking reads that catalog and stores a copy of each chosen dish, unit, and price on the booking line. Meal slots are Breakfast, Lunch, High Tea, and Dinner. Capacity is a count of events for that slot on that date. Cancelled bookings do not consume a seat.

Sign-in uses `accounts` and `auth_sessions`. The React app keeps the bearer token in `localStorage` under `caterpro.session` and sends it on each API call. `/login` is one form: username or mobile number, and password. `POST /api/auth/login` does not take a role. The account row's role is what later routes check. Customers can still open a create-account form from that page. `backend/create_admin.py` writes username `admin` with a bcrypt password hash.

Customer booking and the customer's own list require a customer session. Kitchen routes require staff, admin, or superadmin. The public menu, slots, meta, and health do not.

## 4. Request path

| Concern | Module |
| --- | --- |
| Settings | `backend/app/config.py` |
| Shop clock | `backend/app/clock.py` |
| Engine, sessions, SQLite pragmas, migrations | `backend/app/database.py` |
| Tables | `backend/app/models.py` |
| Request and response models | `backend/app/schemas.py` |
| Auth errors, booking errors, phone normalization | `backend/app/errors.py` |
| Passwords, sessions, seeding | `backend/app/auth.py` |
| Menu seed and catalog helpers | `backend/app/catalog.py` |
| Slots, quotes, bookings, atomic capacity | `backend/app/service.py` |
| Auth rate limit | `backend/app/ratelimit.py` |
| Security headers | `backend/app/security.py` |
| Production password gate and CORS | `backend/app/hosting.py` |
| Built frontend | `backend/app/spa.py` |
| Routers | `backend/app/routers/health.py`, `auth.py`, `catalog.py`, `bookings.py`, `assistant.py` |
| Menu assistant | `backend/app/assistant.py`. Customer session. Optional `XAI_API_KEY`. |
| App wiring, lifespan, middleware, router registration, SPA mount | `backend/app/main.py` |

Routes commit their own session. `get_db` rolls the session back when a domain error escapes.

## 5. Booking rules

An event has a type, a date, a meal slot, a guest count, a service style (Buffet, Plated, or Drop-off Boxes), a venue address, a contact phone, optional notes, and one or more dishes.

The subtotal is the sum of quantity times the dish price at the moment of booking. The total is that same amount. The line keeps the dish name, dietary mark, unit, quantity, and unit price.

Status moves one step at a time: `pending` → `confirmed` → `preparing` → `dispatched` → `completed`. Kitchen staff can cancel from any step before completed. A customer can cancel only while the booking is pending or confirmed, and only before the meal's start time in `SHOP_TIMEZONE`.

A slot is closed once that start time has passed. It is full when the per-date counter in `slot_holds` reaches the slot capacity. Reserving a seat is one conditional update: `booked_count` increments only while it is still below capacity, and the statement must change exactly one row. Cancellation decrements that counter. Breakfast holds 4 events, high tea holds 4, and lunch and dinner hold 6. Prices and quantities are integers. Line totals are `price * quantity` in whole rupees.

`POST /api/auth/login` and `POST /api/auth/register` share a sliding window per client address (`AUTH_RATE_LIMIT`, `AUTH_RATE_WINDOW_SECONDS`). Past the window the response is `429` with `Retry-After`. Responses also send `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and a `Content-Security-Policy` that allows the built client, its fonts, menu image URLs, and Swagger UI on `/docs`.

## 6. Production hosting

Locally, Vite serves the React app and proxies `/api`. In production, one Uvicorn process serves both. The build output is `frontend/dist`. FastAPI returns `index.html` for client routes such as `/login`, `/catalog`, `/book`, `/bookings`, `/staff`, and `/staff/catalog`, and returns a real file when the path is a built file. A path with a file extension that is not in the build is a 404, not the HTML fallback. A path under `/api` is never replaced with `index.html`. `GET /api/health` returns `{"status": "ok"}`.

The shop clock uses `SHOP_TIMEZONE` (default `Asia/Kolkata`) and stores a naive wall time, so a UTC host still follows the shop's day. SQLite stays the database. `DATABASE_URL=sqlite:////data/caterpro.db` is the absolute file on the Render disk. A relative URL such as `sqlite:///./data/caterpro.db` is resolved from the `backend/` directory. CORS origins come from the environment. When they are unset, local defaults stay on the Vite origins, and a production process does not open those localhost origins.

`CATERPRO_ENV=production` does not create the staff or demo customer logins. Superadmin and admin are seeded when missing. Production refuses to start while a missing superadmin or admin account would be created with a demo or blank password, or while an existing superadmin or admin account still accepts a demo password. `ALLOW_DEFAULT_PASSWORDS=true` turns that refusal into a startup warning and the process continues. A configured demo password is not a problem when that superadmin or admin account already exists. Existing password hashes are not rewritten.

`render.yaml` describes the Render service. The repository does not deploy it. The process binds `0.0.0.0:$PORT` and runs with one worker because the SQLite disk is single-instance.

## 7. Beyond one instance

SQLite on the Render disk is the right store for one instance. It is not a shared database for a second instance. Two processes writing one file will corrupt it or block on the lock.

Take a copy off the host with the SQLite backup API so a live WAL is included:

```bash
sqlite3 /data/caterpro.db ".backup /tmp/caterpro-backup.db"
```

Copy that file to object storage or another machine. Do not copy the live file, the `-wal`, and the `-shm` by hand while the process is writing.

A larger deployment changes `DATABASE_URL` to a PostgreSQL URL. SQLAlchemy and Alembic already sit between the app and the database. The slot update and `ON CONFLICT DO NOTHING` are valid on PostgreSQL as well as SQLite. Plan the move as a new Alembic environment against an empty Postgres database, then load the backup. Do not point a second Render instance at the same SQLite file.
