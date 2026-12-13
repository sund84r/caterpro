# Decisions

## 1. Follow the shop layering, keep the catering domain small

CaterPro uses the same monorepo and the same API → service → SQLAlchemy → SQLite path as a single-shop ordering app. It does not copy that shop's catalog of cuts, referrals, subscriptions, or payments. The domain is a catering menu and an event booking.

## 2. SQLite file, with absolute URLs at the boundary

Development uses `sqlite:///./data/caterpro.db`, resolved from `backend/` so the working directory does not move the file. Render uses `sqlite:////data/caterpro.db` on the mounted disk. The app runs with one Uvicorn worker because a SQLite file and a Render disk are single-instance.

Connections set `PRAGMA foreign_keys=ON`, `PRAGMA journal_mode=WAL`, and a busy timeout.

## 3. Naive shop clock

`SHOP_TIMEZONE` defaults to `Asia/Kolkata`. The clock returns a naive wall time and tests can freeze it. Booking dates, the cancellation cutoff, and "has this meal started" all use that clock, including when the host is UTC.

## 4. Bearer sessions and scrypt passwords

Passwords are hashed with `hashlib.scrypt`. Only the hash is stored. A session is a random token. The database stores its SHA-256. The browser keeps the token in `localStorage` under `caterpro.session` and sends `Authorization: Bearer`. Sessions last 14 days.

Roles are `customer`, `staff`, `admin`, and `superadmin`. Registration creates a customer. The Admin sign-in door accepts staff and admin so the kitchen can use one form. Superadmin is refused on the customer and admin doors.

## 5. Production does not ship the demo kitchen customer

Demo passwords are `CaterPro-Superadmin`, `CaterPro-Admin`, `CaterPro-Staff`, and `CaterPro-Customer`. They are for a laptop. In production, staff and the demo customer are not created. Startup refuses a demo or blank superadmin or admin password when that account is missing or when the stored hash still matches a demo password. `ALLOW_DEFAULT_PASSWORDS=true` logs a warning and continues. Stored passwords are never overwritten by environment values.

## 6. Capacity is events per meal per day

Meal slots are standing rows: Breakfast, Lunch, High Tea, Dinner. Each has a daily event capacity. A booking occupies one seat on its event date. Cancelling frees the seat. The count is not a guest count. Guest count is a separate field and is checked against each dish's minimum.

## 7. Prices are integer rupees, snapshotted on the line

Menu prices are whole rupees. The booking stores `subtotal` and `total`. For this version they are equal: there is no tax or service fee. Each line copies the dish name, dietary mark, unit, quantity, unit price, and line total so a later menu edit does not change a booking that was already sent.

## 8. Cancellation cutoff is the meal start

A customer may cancel while the status is `pending` or `confirmed` and the shop clock is still before the meal's start on the event date. After the kitchen moves the booking to `preparing`, the customer cannot cancel. Kitchen staff can still cancel until the booking is completed. Status otherwise advances one step only.

## 9. One process serves the API and the built client

Production does not run a separate static host. FastAPI serves `frontend/dist`. Client routes receive `index.html`. A missing file that has an extension is a 404. `/api/*` is never replaced with `index.html`. `GET /api/health` is the process health check.

## 10. Hidden dishes stay in the database

The kitchen hides a category or a dish. Past booking lines keep their copied name and price. The public menu omits unavailable dishes and inactive categories. Seeing the hidden rows requires a kitchen session.
