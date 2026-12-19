# Decisions

## 1. Follow the shop layering, keep the catering domain small

CaterPro uses the same monorepo and the same API → service → SQLAlchemy → SQLite path as a single-shop ordering app. It does not copy that shop's catalog of cuts, referrals, subscriptions, or payments. The domain is a catering menu and an event booking.

## 2. SQLite file, with absolute URLs at the boundary

Development uses `sqlite:///./data/caterpro.db`, resolved from `backend/` so the working directory does not move the file. Render uses `sqlite:////data/caterpro.db` on the mounted disk. The app runs with one Uvicorn worker because a SQLite file and a Render disk are single-instance.

Connections set `PRAGMA foreign_keys=ON`, `PRAGMA journal_mode=WAL`, and a busy timeout.

## 3. Naive shop clock

`SHOP_TIMEZONE` defaults to `Asia/Kolkata`. The clock returns a naive wall time and tests can freeze it. Booking dates, the cancellation cutoff, and "has this meal started" all use that clock, including when the host is UTC.

## 4. Bearer sessions and scrypt passwords

Passwords are hashed with `hashlib.scrypt` and a random salt. Only that hash is stored. There is no reversible copy of the password. A session is a random token. The database stores its SHA-256. The browser keeps the token in `localStorage` under `caterpro.session` and sends `Authorization: Bearer`. Sessions last 14 days.

Login and register share a sliding window (`AUTH_RATE_LIMIT` attempts per `AUTH_RATE_WINDOW_SECONDS`, per client address). The next attempt is `429` with `Retry-After`. Auth failures use `AuthError`. Booking and catalog rules use `BookingError`.

Every response sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and a content security policy that allows the built pages and `/docs`.

Roles are `customer`, `staff`, `admin`, and `superadmin`. Registration creates a customer. There is one sign-in form. The stored account role is what the API checks. The client does not choose a door. `backend/create_admin.py` stores the local admin password with bcrypt. Other passwords stay scrypt. `verify_password` accepts both.

## 5. Production does not ship the demo kitchen customer

Demo passwords are `CaterPro-Superadmin`, `CaterPro-Admin`, `CaterPro-Staff`, and `CaterPro-Customer`. They are for a laptop. In production, staff and the demo customer are not created. Startup refuses a demo or blank superadmin or admin password when that account is missing or when the stored hash still matches a demo password. `ALLOW_DEFAULT_PASSWORDS=true` logs a warning and continues. Stored passwords are never overwritten by environment values.

## 6. Capacity is an atomic per-day counter

Meal slots are standing rows: Breakfast, Lunch, High Tea, Dinner. Each has a daily event capacity. `slot_holds` stores `booked_count` for one slot on one date. A booking reserves a seat with:

```sql
UPDATE slot_holds
SET booked_count = booked_count + 1
WHERE meal_slot_id = :slot AND event_date = :day AND booked_count < :capacity
```

The seat is taken only when that update changes one row. A second request that races waits on SQLite's write lock and then sees the new count. Cancellation runs the matching decrement while `booked_count > 0`. The count is events, not guests. Guest count is checked against each dish's minimum.

## 7. Prices are integer rupees, snapshotted on the line

Menu prices and quantities are integers. Line totals are `price * quantity` in whole rupees, not binary floats. The booking stores `subtotal` and `total`. For this version they are equal: there is no tax or service fee. Each line copies the dish name, dietary mark, unit, quantity, unit price, and line total so a later menu edit does not change a booking that was already sent.

## 8. Cancellation cutoff is the meal start

A customer may cancel while the status is `pending` or `confirmed` and the shop clock is still before the meal's start on the event date. After the kitchen moves the booking to `preparing`, the customer cannot cancel. Kitchen staff can still cancel until the booking is completed. Status otherwise advances one step only.

## 9. One process serves the API and the built client

Production does not run a separate static host. FastAPI serves `frontend/dist`. Client routes receive `index.html`. A missing file that has an extension is a 404. `/api/*` is never replaced with `index.html`. `GET /api/health` is the process health check.

Routes live in `backend/app/routers/`. `main.py` builds the app, runs startup seeding, adds CORS and security headers, registers the routers, and mounts the SPA.

## 10. SQLite stays until there is a second instance

One Render instance and one disk file is the deployment. Back up with `sqlite3 /data/caterpro.db ".backup …"` so the WAL is included, and store that file off the host. Scaling out means PostgreSQL in `DATABASE_URL`, not a second process on the same SQLite file. The slot SQL is written so that move does not need a new reservation algorithm.

## 11. Hidden dishes stay in the database

The kitchen hides a category or a dish. Past booking lines keep their copied name and price. The public menu omits unavailable dishes and inactive categories. Seeing the hidden rows requires a kitchen session.

## 12. The menu assistant calls the model from the API

`POST /api/assistant/chat` requires a customer session. When `XAI_API_KEY` is set, the API sends the CaterPro system prompt and the live menu to `https://api.grok.com/v1/responses` with model `grok-4.7` and `store: false`. The browser never sees the key. Dish names in the reply are kept only when they exist on the current menu. With no key, or if that call fails, the same route returns a local plan from the menu, the order, and the booking history the client already sent. The book page also plans on the device first so a chip does not wait on the network.
