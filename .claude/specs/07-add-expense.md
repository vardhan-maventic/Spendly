# Spec: Add Expense

## Overview
Signed-in users can see their spending on the profile page but have no way to
record any: every figure comes from seed data. This step replaces the
`/expenses/add` stub with a form that saves an expense (amount, category, date
and optional description) to the current user's account, so that the profile
totals, category breakdown and recent transactions reflect real data. It is the
first of the three expense management steps (add, edit, delete).

## Depends on
- Step 01: Database setup (`expenses` table)
- Step 02: Registration
- Step 03: Login and Logout (session holds `user_id`)
- Step 05: Profile backend routes (the profile page reads from the database)
- Step 06: Date filter on the profile page

## Routes
- `GET /expenses/add` — show the empty form, date prefilled with today — logged-in
- `POST /expenses/add` — validate and save the expense — logged-in

Both methods:
- Redirect to `login` when there is no `user_id` in the session.
- If the session's user no longer exists (`get_user_by_id` returns `None`),
  clear the session and redirect to `login`.

`POST` outcomes:
- Valid: insert the row, then redirect to `url_for("profile", added=1)`.
- Invalid input: re-render the form (status 200) with one error message and the
  entered values kept. Nothing is saved.
- Missing or wrong CSRF token: `abort(400)`. Nothing is saved.

## Database changes
No database changes to the schema. The `expenses` table in `database/db.py`
already has every column needed.

Add one helper to `database/db.py`:
`create_expense(user_id, amount, category, date, description)`, which inserts
one row and returns the new id.

## Templates
- **Create:** `templates/add_expense.html` — form with:
  - `amount`: number input, `step="0.01"`, `min="0.01"`, required
  - `category`: select, required, with an empty placeholder option
  - `date`: date input, required
  - `description`: text input, optional, `maxlength="200"`
  - hidden `csrf_token`
  - a submit button and a "Back to profile" link
- **Modify:** `templates/profile.html`
  - Add an "Add expense" link to `url_for('add_expense')` in the user card, so
    it is visible with or without transactions and on small screens.
  - Show "Expense added." when `request.args.get("added")` is set.

## Files to change
- `app.py` — implement `add_expense` for GET and POST; add the category list and
  validation helper
- `database/db.py` — add `create_expense`
- `templates/profile.html` — link and success message
- `static/css/profile.css` — styles for the link and success message, only if
  the existing classes are not enough
- `CLAUDE.md` — mark `GET /expenses/add` (and `POST`) as implemented in the
  route table

## Files to create
- `templates/add_expense.html`
- `static/css/add-expense.css` — only if the existing form classes in
  `style.css` do not cover the select element
- `tests/test_add_expense.py`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles and no `<style>` tags
- DB logic stays in `database/db.py`; no SQL in `app.py`
- Internal links and the form action use `url_for()`
- Take `user_id` only from the session, never from the form or query string
- Categories are a fixed list, defined once in `app.py` and passed to the
  template: Food, Transport, Bills, Health, Entertainment, Shopping, Other
- Server-side validation is required even where the HTML input also checks:
  - All of amount, category and date are present
  - Amount is a finite number (reject `nan` and `inf`), greater than 0 and at
    most 10,000,000, with no more than two decimal places
  - Category is exactly one of the fixed list
  - Date is a real `YYYY-MM-DD` date (reuse `_is_iso_date`) and not in the future
  - Description is trimmed, at most 200 characters, and stored as `NULL` when
    empty
- CSRF protection for this form uses the standard library only: a random token
  from `secrets` stored in the session, sent as a hidden field and compared with
  `secrets.compare_digest`
- Do not implement the edit or delete stubs
- Vanilla JS only; this feature should not need any

## Definition of done
- [ ] Visiting `/expenses/add` while signed out redirects to `/login`
- [ ] The profile page has an "Add expense" link that opens the form
- [ ] The form shows all seven categories and today's date by default
- [ ] Submitting a valid expense returns to the profile page with
      "Expense added."
- [ ] The new expense raises the total spent and transaction count and appears
      in the category breakdown
- [ ] An expense dated today appears in recent transactions
- [ ] An expense with no description saves and displays without "None"
- [ ] An empty, zero, negative, non-numeric, `nan` or `inf` amount shows an
      error and saves nothing
- [ ] An unknown category, an invalid or future date, or a description over 200
      characters shows an error and saves nothing
- [ ] After an error, the entered values are still in the form
- [ ] A `POST` without a valid CSRF token returns 400 and saves nothing
- [ ] One user's new expense never appears on another user's profile
- [ ] `pytest` passes
