# CaterPro AI Development Rules

## 1. Read this file first

Before doing any coding, read this file and understand the project.

Also inspect:

- README.md
- docs/architecture.md
- docs/decisions.md

Do not start coding blindly.

## 2. What is already built

CaterPro is a catering menu and event-booking app.

- Accounts and bearer sessions for customer, staff, admin, and superadmin.
- A seeded menu: Starters, Main Course, Rice & Biryani, Breads, Desserts, Beverages, Live Counters.
- Meal slots with a per-day event capacity.
- Customer event booking, quote, cancellation before the meal starts, and a kitchen status flow from pending through completed.
- One Render web service that serves the built frontend and the API.

Do not rebuild that stack. Extend it.

## 3. Multiple AI agents

This repository can be worked on by more than one developer or agent.

Respect existing work. Do not overwrite unrelated changes.

## 4. Git branch rule

Never work directly on `main`.

Always work on a feature branch.

## 5. Before starting

Run:

```bash
git status
git branch --show-current
```

## 6. Before coding

Inspect the existing code: project structure, architecture, components, APIs, database tables, and dependencies.

Do not rewrite a module to solve a local problem.

## 7. Scope

Only modify files necessary for the assigned task.

## 8. Git safety

Do not run these unless explicitly instructed:

```bash
git reset --hard
git clean -fd
git checkout .
git restore .
git push --force
```

## 9. Secrets

Never commit `.env`, passwords, API keys, tokens, database credentials, or private keys.

Use `.env.example` for required environment variables. Do not replace a stored password from an environment variable on startup.

## 10. Dependencies

Do not install a package the app does not already use unless the task needs it.

Frontend: React 18, TypeScript, Vite, Tailwind, React Router, TanStack Query, React Hook Form, Zod, Lucide.

Backend: FastAPI, Uvicorn, SQLAlchemy 2, Alembic, Pydantic v2, Pytest, httpx.

## 11. Database

Do not delete the database to fix a development problem.

Schema changes go through Alembic. Keep `backend/tests/test_hosting.py` able to compare migrated columns with the models.

## 12. Layering

Keep this path:

API route → service function → SQLAlchemy → SQLite.

Domain failures raise `BookingError`. The shop clock is `app.state.clock`. Do not read UTC `datetime.now()` for booking rules.

`CATERPRO_ENV=production` must not seed the demo customer or staff account, and must keep the demo-password refusal unless `ALLOW_DEFAULT_PASSWORDS=true`.

## 13. Testing

Before saying a task is complete:

1. From `backend/`, run `python -m pytest`.
2. From `frontend/`, run `npm run build`.
3. Inspect `git diff` and make sure unrelated files were not changed.

## 14. Commits

Make small, focused commits. Examples:

```text
feat: add a service style fee
fix: reject a booking after the meal starts
docs: update the booking status flow
```

## 15. Documentation

If an important architectural decision is made, update `docs/decisions.md`.

If the architecture changes, update `docs/architecture.md`.

## 16. Completion report

When finished, report:

### Changed

Files modified.

### Added

Files created.

### Tests

Tests and checks executed.

### Git

Current branch and commit.

### Notes

Assumptions, unresolved issues, or possible conflicts.

# Core principle

Protect existing work. Make small, safe, tested changes.
