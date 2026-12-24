# Spec: Login and Logout

## Overview
This feature lets a registered user sign in and sign out. The login form submits
to `/login`, the password is checked against the stored hash and the user's
identity is kept in Flask's signed session cookie. `/logout` clears it. Today the
form returns "405 Method Not Allowed" and `/logout` returns a placeholder string.
Profile and expense tracking (Steps 4 to 9) all need to know who is signed in.

## Depends on
- Step 1: Database setup (`users` table, `get_db()`, `seed_db()`)
- Step 2: Registration (`create_user()`, lowercased emails, hashed passwords)

## Routes
- `GET /login` — render the login form; redirect to landing if already signed in — public
- `POST /login` — check credentials, start the session, redirect to landing — public
- `GET /logout` — clear the session, redirect to landing — public (harmless when
  signed out); replaces the stub

`/register` (`GET` and `POST`) also redirects to landing when already signed in.

## Database changes
No database changes. `users` already has `email` and `password_hash`.

One new helper in `database/db.py`:
- `get_user_by_email(email)` — returns the user row (`id`, `name`, `email`,
  `password_hash`) or `None`, and closes the connection

## Templates
- **Create:** none
- **Modify:**
  - `templates/base.html` — when signed in, the nav shows the user's name and a
    "Sign out" link (`url_for('logout')`) in place of "Sign in" and "Get started"
  - `templates/login.html` — keep the entered email after a failed attempt
    (never the password)

## Files to change
- `app.py` — set `secret_key`, accept `GET` and `POST` on `/login`, implement
  `/logout`, redirect signed-in users away from `/register`
- `database/db.py` — add `get_user_by_email()`
- `templates/base.html`
- `templates/login.html`
- `static/css/style.css` — style the signed-in nav and keep "Sign out" visible at
  600px and below

## Files to create
None.

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug; verify with `check_password_hash`
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No database logic in routes
- Read `secret_key` from the `SECRET_KEY` environment variable, falling back to
  `secrets.token_hex(32)`. Never commit a key. With the fallback, restarting the
  server (including a debug reload) signs everyone out
- Trim and lowercase the email, as registration does
- Do not trim or otherwise alter the password
- Do not enforce a minimum password length on login (the demo password is 7
  characters)
- Show the same error, "Invalid email or password.", for an unknown email, a
  wrong password and a blank field
- Call `session.clear()` before storing the new user on login
- Store only `user_id` and `user_name` in the session
- The mobile rule `.nav-links a:not(.nav-cta)` hides plain links, so "Sign out"
  must not be caught by it
- Do not implement `/profile` or the expense routes, and do not add
  login-required protection yet

## Definition of done
- [ ] `GET /login` renders the form
- [ ] Signing in as `demo@spendly.com` / `demo123` redirects to the landing page
- [ ] A newly registered account can sign in
- [ ] The email is accepted in any letter case
- [ ] A wrong password, an unknown email and a blank field show the same error
      and do not sign the user in
- [ ] After a failed attempt the email is kept and the password is empty
- [ ] While signed in, the nav shows the user's name and "Sign out" on every page
- [ ] "Sign out" is visible at a width of 600px or less
- [ ] While signed in, `/login` and `/register` redirect to the landing page
- [ ] `/logout` redirects to the landing page and the nav shows "Sign in" again
- [ ] Visiting `/logout` while signed out causes no error
- [ ] The registration success message still appears on the login page
- [ ] The app starts and runs without errors on port 5001
