import os
import secrets
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import (
    Flask,
    abort,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from database.db import (
    create_expense,
    create_user,
    get_category_totals,
    get_expense_summary,
    get_recent_expenses,
    get_user_by_email,
    get_user_by_id,
    init_db,
    seed_db,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

CATEGORIES = (
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
)
MAX_AMOUNT = Decimal("10000000")
MAX_DESCRIPTION_LENGTH = 200

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Formatting helpers                                                  #
# ------------------------------------------------------------------ #

def _initials(name):
    """Return the first letters of the first and last words of a name."""
    words = name.split()
    return "".join(word[0] for word in words[:1] + words[1:][-1:]).upper()


def _format_date(value, pattern):
    """Format the date part of a stored ISO date or timestamp."""
    return date.fromisoformat(value[:10]).strftime(pattern)


def _is_iso_date(value):
    """Return True if value is a real date written as YYYY-MM-DD."""
    try:
        # The round trip rejects other ISO forms, such as 20261224.
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _parse_date_filter(args):
    """Read the optional from and to dates from the query string.

    Returns the values to show in the form, the bounds to query with and an
    error message. Rejected input leaves both bounds unset.
    """
    start = args.get("from", "").strip()
    end = args.get("to", "").strip()
    values = {"from": start, "to": end}
    unfiltered = {"date_from": None, "date_to": None}

    if any(value and not _is_iso_date(value) for value in (start, end)):
        return values, unfiltered, "Enter dates as YYYY-MM-DD."
    if start and end and start > end:
        error = "The From date must be on or before the To date."
        return values, unfiltered, error

    return values, {"date_from": start or None, "date_to": end or None}, None


def _parse_amount(value):
    """Return (amount, error) for the amount typed into the expense form."""
    try:
        amount = Decimal(value)
    except InvalidOperation:
        return None, "Enter the amount as a number."

    if not amount.is_finite():
        return None, "Enter the amount as a number."
    if amount <= 0:
        return None, "Amount must be greater than 0."
    if amount > MAX_AMOUNT:
        return None, f"Amount must be at most {MAX_AMOUNT:,}."
    if amount != amount.quantize(Decimal("0.01")):
        return None, "Amount can have at most two decimal places."

    return float(amount), None


def _parse_expense_form(form):
    """Read and validate the add-expense form.

    Returns the values to show in the form, the fields to save and an error
    message. The fields are None when there is an error.
    """
    values = {
        name: form.get(name, "").strip()
        for name in ("amount", "date", "description")
    }
    # Not trimmed: the category must match the list exactly.
    values["category"] = form.get("category", "")

    if not (values["amount"] and values["category"] and values["date"]):
        return values, None, "Amount, category and date are required."

    amount, error = _parse_amount(values["amount"])
    if error:
        return values, None, error
    if values["category"] not in CATEGORIES:
        return values, None, "Choose a category from the list."
    if not _is_iso_date(values["date"]):
        return values, None, "Enter the date as YYYY-MM-DD."
    if values["date"] > date.today().isoformat():
        return values, None, "Date cannot be in the future."
    if len(values["description"]) > MAX_DESCRIPTION_LENGTH:
        error = f"Description must be at most {MAX_DESCRIPTION_LENGTH} characters."
        return values, None, error

    fields = {
        "amount": amount,
        "category": values["category"],
        "date": values["date"],
        "description": values["description"] or None,
    }
    return values, fields, None


# ------------------------------------------------------------------ #
# CSRF protection                                                     #
# ------------------------------------------------------------------ #

def _csrf_token():
    """Return this session's CSRF token, creating it on first use."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def _is_valid_csrf_token(value):
    """Return True if value matches the token stored in the session."""
    token = session.get("csrf_token")
    # Compare bytes: compare_digest rejects non-ASCII strings.
    return bool(token) and secrets.compare_digest(token.encode(), value.encode())


# ------------------------------------------------------------------ #
# Routes                                                             #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("landing"))

    if request.method != "POST":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not (name and email and password):
        error = "All fields are required."
    elif "@" not in email:
        error = "Enter a valid email address."
    elif len(password) < 8:
        error = "Password must be at least 8 characters."
    elif create_user(name, email, password) is None:
        error = "An account with that email already exists."
    else:
        return redirect(url_for("login", registered=1))

    return render_template("register.html", error=error, name=name, email=email)


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("landing"))

    if request.method != "POST":
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    user = get_user_by_email(email) if email and password else None

    if user is None or not check_password_hash(user["password_hash"], password):
        error = "Invalid email or password."
        return render_template("login.html", error=error, email=email)

    session.clear()
    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    return redirect(url_for("profile"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))
    if get_user_by_id(user_id) is None:
        session.clear()
        return redirect(url_for("login"))

    values = {"date": date.today().isoformat()}
    error = None

    if request.method == "POST":
        if not _is_valid_csrf_token(request.form.get("csrf_token", "")):
            abort(400)

        values, fields, error = _parse_expense_form(request.form)
        if error is None:
            create_expense(user_id, **fields)
            return redirect(url_for("profile", added=1))

    return render_template(
        "add_expense.html",
        values=values,
        error=error,
        categories=CATEGORIES,
        today=date.today().isoformat(),
        max_amount=MAX_AMOUNT,
        max_description_length=MAX_DESCRIPTION_LENGTH,
        csrf_token=_csrf_token(),
    )


@app.route("/profile")
def profile():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    account = get_user_by_id(user_id)
    if account is None:
        # Clear first, or /login would treat the visitor as signed in.
        session.clear()
        return redirect(url_for("login"))

    created_at = account["created_at"]
    user = {
        "initials": _initials(account["name"]),
        "name": account["name"],
        "email": account["email"],
        "member_since": _format_date(created_at, "%B %Y") if created_at else "—",
    }
    filter_values, bounds, filter_error = _parse_date_filter(request.args)
    categories = get_category_totals(user_id, **bounds)
    summary = get_expense_summary(user_id, **bounds)
    stats = {
        "total_spent": summary["total_spent"],
        "transaction_count": summary["transaction_count"],
        "top_category": categories[0]["name"] if categories else "—",
    }
    transactions = [
        {
            "date": _format_date(row["date"], "%d %b %Y"),
            "description": row["description"] or "",
            "category": row["category"],
            "amount": row["amount"],
        }
        for row in get_recent_expenses(user_id, **bounds)
    ]

    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        transactions=transactions,
        categories=categories,
        filter_values=filter_values,
        filter_error=filter_error,
        is_filtered=any(bounds.values()),
    )


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
