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

### Frontend

- React 18
- TypeScript
- Vite
- Tailwind CSS
- Lucide React
- TanStack Query
- React Hook Form
- Zod
- React Router v6

The dev server listens on port 5173 and proxies `/api` to `http://127.0.0.1:8000`.

### Backend

- Python 3.12
- FastAPI
- Pydantic v2 and pydantic-settings
- SQLAlchemy 2.0
- Alembic
- Uvicorn
- Pytest and httpx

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

Sign-in uses `accounts` and `auth_sessions`. The React app keeps the bearer token in `localStorage` under `caterpro.session` and sends it on each API call. `/login` offers Customer and Admin, plus Create customer account. The Admin door accepts admin and staff. It does not accept superadmin. `POST /api/auth/login` with `role=customer` or `role=admin` refuses the superadmin account. Superadmin signs in only when the request sends `role=superadmin`.

Customer booking and the customer's own list require a customer session. Kitchen routes require staff, admin, or superadmin. The public menu, slots, meta, and health do not.

## 4. Request path

| Concern | Module |
| --- | --- |
| Settings | `backend/app/config.py` |
| Shop clock | `backend/app/clock.py` |
| Engine, sessions, SQLite pragmas, migrations | `backend/app/database.py` |
| Tables | `backend/app/models.py` |
| Request and response models | `backend/app/schemas.py` |
| Domain errors and phone normalization | `backend/app/errors.py` |
| Passwords, sessions, seeding, auth routes | `backend/app/auth.py` |
| Menu queries, kitchen edits, menu seed | `backend/app/catalog.py` |
| Slots, quotes, bookings, status | `backend/app/service.py` |
| Production password gate and CORS | `backend/app/hosting.py` |
| Built frontend | `backend/app/spa.py` |
| App wiring, lifespan, `/api/health` | `backend/app/main.py` |

Routes commit their own session. `get_db` rolls the session back when a domain error escapes.

## 5. Booking rules

An event has a type, a date, a meal slot, a guest count, a service style (Buffet, Plated, or Drop-off Boxes), a venue address, a contact phone, optional notes, and one or more dishes.

The subtotal is the sum of quantity times the dish price at the moment of booking. The total is that same amount. The line keeps the dish name, dietary mark, unit, quantity, and unit price.

Status moves one step at a time: `pending` → `confirmed` → `preparing` → `dispatched` → `completed`. Kitchen staff can cancel from any step before completed. A customer can cancel only while the booking is pending or confirmed, and only before the meal's start time in `SHOP_TIMEZONE`.

A slot is closed once that start time has passed. It is full when non-cancelled bookings for that date reach the slot capacity. Breakfast holds 4 events, high tea holds 4, and lunch and dinner hold 6.

## 6. Production hosting

Locally, Vite serves the React app and proxies `/api`. In production, one Uvicorn process serves both. The build output is `frontend/dist`. FastAPI returns `index.html` for client routes such as `/login`, `/catalog`, `/book`, `/bookings`, `/staff`, and `/staff/catalog`, and returns a real file when the path is a built file. A path with a file extension that is not in the build is a 404, not the HTML fallback. A path under `/api` is never replaced with `index.html`. `GET /api/health` returns `{"status": "ok"}`.

The shop clock uses `SHOP_TIMEZONE` (default `Asia/Kolkata`) and stores a naive wall time, so a UTC host still follows the shop's day. SQLite stays the database. `DATABASE_URL=sqlite:////data/caterpro.db` is the absolute file on the Render disk. A relative URL such as `sqlite:///./data/caterpro.db` is resolved from the `backend/` directory. CORS origins come from the environment. When they are unset, local defaults stay on the Vite origins, and a production process does not open those localhost origins.

`CATERPRO_ENV=production` does not create the staff or demo customer logins. Superadmin and admin are seeded when missing. Production refuses to start while a missing superadmin or admin account would be created with a demo or blank password, or while an existing superadmin or admin account still accepts a demo password. `ALLOW_DEFAULT_PASSWORDS=true` turns that refusal into a startup warning and the process continues. A configured demo password is not a problem when that superadmin or admin account already exists. Existing password hashes are not rewritten.

`render.yaml` describes the Render service. The repository does not deploy it. The process binds `0.0.0.0:$PORT` and runs with one worker because the SQLite disk is single-instance.
