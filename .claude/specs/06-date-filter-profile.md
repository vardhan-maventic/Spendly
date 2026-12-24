# Spec: Date Filter for Profile Page

## Overview
This feature lets a signed-in user narrow the `/profile` page to a date range.
Since Step 5 the page has always shown all-time figures, so there is no way to
see what was spent in a particular week or month. A "From" and "To" filter
applies to the summary stats, the transaction table and the category breakdown
together, so the three always describe the same set of expenses.

## Depends on
- Step 1: Database setup (`users` and `expenses` tables, `get_db()`)
- Step 3: Login and Logout (`user_id` stored in the session)
- Step 4: Profile page design (`templates/profile.html`)
- Step 5: Backend routes for profile page (the query helpers being extended)

## Routes
No new routes.

- `GET /profile` — existing route; now accepts two optional query parameters,
  `from` and `to`, both `YYYY-MM-DD` — logged-in only

## Database changes
No database changes. `expenses.date` in `database/db.py` is already stored as
ISO `YYYY-MM-DD` text, which compares correctly as a string.

These existing helpers in `database/db.py` gain optional `date_from=None` and
`date_to=None` arguments:
- `get_recent_expenses(user_id, limit=10, date_from=None, date_to=None)`
- `get_expense_summary(user_id, date_from=None, date_to=None)`
- `get_category_totals(user_id, date_from=None, date_to=None)`

## Templates
- **Create:** none
- **Modify:**
  - `templates/profile.html`
    - Add a filter form between the user card and the summary stats:
      `method="get"`, action `url_for('profile')`, two `<input type="date">`
      fields labelled "From" and "To", an "Apply" button and a "Clear" link to
      `url_for('profile')`
    - Keep the submitted dates filled in after the page reloads
    - Show the filter error message when the input is rejected
    - When a filter is active, the empty states say there are no expenses in the
      selected dates

## Files to change
- `app.py` — read and validate `from` and `to`, pass them to the three helpers
- `database/db.py` — add the optional date bounds to the three helpers
- `templates/profile.html` — filter form, error message, filtered empty states
- `static/css/profile.css` — style the filter form and error message
- `tests/test_profile.py` — cover filtering, validation and per-user isolation

## Files to create
None.

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — no f-strings or string formatting in SQL,
  including for the optional date bounds
- Passwords hashed with werkzeug (auth is unchanged in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles
- No database logic in `app.py`
- No JavaScript is needed; the filter is a plain GET form
- Parse and validate the dates in a helper in `app.py`, not in the body of
  `profile()`
- Take the user id only from `session["user_id"]`; every expense query still
  filters by `user_id`
- Both bounds are inclusive
- Either bound may be given alone
- An empty value means no bound
- A value that is not a real date, or a `from` later than `to`, shows an error
  message and the unfiltered page with status 200 — never a 500
- Stats and category totals cover every expense in the range, not only the ten
  shown in the table
- The table shows the ten newest expenses in the range
- With no parameters the page behaves exactly as it did after Step 5
- Do not implement any stub route

## Definition of done
- [ ] `/profile` with no parameters shows the same figures as before
- [ ] Visiting `/profile?from=2026-01-01` while signed out redirects to `/login`
- [ ] Choosing a "From" and "To" date and pressing "Apply" updates the stats, the
      table and the category breakdown together
- [ ] Expenses dated exactly on the "From" or "To" date are included
- [ ] Filtering with only "From", or only "To", works
- [ ] The chosen dates stay in the inputs after applying
- [ ] "Clear" returns to the unfiltered page with empty inputs
- [ ] A range with no expenses shows ₹0.00, 0 transactions, `—` as top category
      and both filtered empty-state messages
- [ ] A "From" date later than the "To" date shows an error and unfiltered data
- [ ] `/profile?from=abc` shows an error and does not crash
- [ ] A filtered page never shows another user's expenses
- [ ] The filter form is usable on a narrow (mobile) screen
- [ ] `pytest` passes
- [ ] The app starts and runs without errors on port 5001
