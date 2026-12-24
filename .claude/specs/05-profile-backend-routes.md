# Spec: Backend Routes for Profile Page

## Overview
This feature connects the `/profile` page to the database. Step 4 built the
layout with hardcoded sample data, so every signed-in user currently sees "Demo
User" and the same eight transactions. After this step the user card, summary
stats, transaction table and category breakdown all come from the signed-in
user's own rows in `users` and `expenses`. It must be in place before adding,
editing and deleting expenses (Steps 7 to 9), so their results have somewhere to
show.

## Depends on
- Step 1: Database setup (`users` and `expenses` tables, `get_db()`, `seed_db()`)
- Step 2: Registration (`create_user()`)
- Step 3: Login and Logout (`user_id` stored in the session)
- Step 4: Profile page design (`templates/profile.html` and its context variables)

## Routes
No new routes.

- `GET /profile` — existing route; now renders database data — logged-in only

## Database changes
No database changes. `users` and `expenses` in `database/db.py` already have
every column needed.

New read helpers in `database/db.py`, each closing its own connection:
- `get_user_by_id(user_id)` — returns `id`, `name`, `email`, `created_at`, or
  `None`. It does not select `password_hash`
- `get_recent_expenses(user_id, limit=10)` — returns `date`, `description`,
  `category`, `amount`, newest first (`date DESC, id DESC`)
- `get_expense_summary(user_id)` — returns the total spent and the number of
  expenses across all of the user's rows; `0` and `0` when there are none
- `get_category_totals(user_id)` — returns `name` and `total` per category,
  largest first, ties broken by name

## Templates
- **Create:** none
- **Modify:**
  - `templates/profile.html` — show an empty-state message in the transactions
    card and the category card when the user has no expenses

## Files to change
- `app.py` — replace the hardcoded data in `profile()` with calls to the helpers
- `database/db.py` — add the four read helpers
- `templates/profile.html` — empty states
- `static/css/profile.css` — style the empty-state message
- `tests/test_profile.py` — cover per-user data, the empty state and a stale
  session

## Files to create
None.

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug (auth is unchanged in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles
- No database logic in `app.py`
- Take the user id only from `session["user_id"]`, never from the URL or query
  string
- Every expense query filters by `user_id`
- Keep the context variable names and keys that `profile.html` already uses:
  `user` (`initials`, `name`, `email`, `member_since`), `stats` (`total_spent`,
  `transaction_count`, `top_category`), `transactions` and `categories`
- Stats and category totals cover all of the user's expenses, not only the ten
  shown in the table
- `top_category` is the first category total, or `—` when there are no expenses
- `initials` are the first letters of the first and last words of the name,
  uppercased; a one-word name gives one letter
- `member_since` is the month and year of `users.created_at`, e.g.
  "January 2026"
- Transaction dates are shown as `DD Mon YYYY`, e.g. "24 Dec 2026"
- A missing description is shown as an empty cell, not "None"
- If the session's user no longer exists, clear the session and redirect to
  login
- Do not implement any stub route

## Definition of done
- [ ] Visiting `/profile` while signed out redirects to `/login`
- [ ] Signing in as `demo@spendly.com` / `demo123` shows the demo user's name,
      email and member-since month
- [ ] On a freshly seeded database the demo profile shows ₹7,500.00, 8
      transactions, top category Shopping, 8 table rows and 7 categories
- [ ] Transactions are listed newest first
- [ ] A newly registered user sees their own name and email, ₹0.00, 0
      transactions, `—` as top category and both empty-state messages
- [ ] One user never sees another user's expenses
- [ ] A user with more than 10 expenses sees 10 rows, while the stats count all
      of them
- [ ] A session pointing to a deleted user redirects to `/login` without error
- [ ] `pytest` passes
- [ ] The app starts and runs without errors on port 5001
