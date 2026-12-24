# Spec: Registration

## Overview
This feature makes the existing registration form work. A visitor submits their
name, email and password, the input is validated, the password is hashed and a
row is added to `users`. Today `/register` only renders the page, so a submitted
form returns "405 Method Not Allowed". It is the first step that writes user
data, and login, profile and expense tracking all depend on real accounts.

## Depends on
- Step 1: Database setup (`users` table, `get_db()`, `init_db()`)

## Routes
- `GET /register` — render the registration form (already implemented) — public
- `POST /register` — validate input, create the user, redirect to login — public

No other new routes. Login handling, sessions and logout are out of scope.

## Database changes
No database changes. `users` in `database/db.py` already has `name`, `email`
(`UNIQUE NOT NULL`), `password_hash` and `created_at`.

One new helper in `database/db.py`:
- `create_user(name, email, password)` — hashes the password, inserts the row,
  closes the connection and returns the new user id. Returns `None` if the email
  is already registered (catch `sqlite3.IntegrityError`).

## Templates
- **Create:** none
- **Modify:**
  - `templates/register.html` — use `url_for('register')` for the form action
    instead of the hardcoded `/register`; keep the entered name and email when
    the form is re-rendered with an error (never the password)
  - `templates/login.html` — show "Account created. Please sign in." when the
    `registered` query parameter is present; use `url_for('login')` for the form
    action

## Files to change
- `app.py` — accept `GET` and `POST` on `/register`
- `database/db.py` — add `create_user()`
- `templates/register.html`
- `templates/login.html`
- `static/css/style.css` — add an `.auth-success` style next to `.auth-error`

## Files to create
None.

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No database logic in the route; it calls `create_user()`
- Trim surrounding whitespace from name and email, and lowercase the email
- Do not trim or otherwise alter the password
- Validate on the server, not only with HTML attributes:
  - all fields are required
  - email contains `@`
  - password is at least 8 characters
- On a validation error or duplicate email, re-render `register.html` with an
  `error` message
- On success, redirect to `url_for('login', registered=1)` so a page refresh
  does not resubmit the form
- Do not use `flash()` or sessions; no `SECRET_KEY` is needed in this step
- Do not implement `POST /login` or any stub route

## Definition of done
- [ ] `GET /register` still renders the form
- [ ] Submitting valid details redirects to the login page with the success message
- [ ] The new row in `users` has a hashed password, not plain text
- [ ] Registering the same email again, in any letter case, shows an error and adds no row
- [ ] A password shorter than 8 characters shows an error and adds no row
- [ ] A blank or whitespace-only name shows an error and adds no row
- [ ] After an error, the name and email fields keep their values and the password is empty
- [ ] Registering `demo@spendly.com` shows the duplicate email error
- [ ] The app starts and runs without errors on port 5001
