import os
import secrets

from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database.db import create_user, get_db, get_user_by_email, init_db, seed_db

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Routes                                                              #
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


@app.route("/profile")
def profile():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    # Hardcoded sample data until the profile is connected to the database.
    user = {
        "initials": "DU",
        "name": "Demo User",
        "email": "demo@spendly.com",
        "member_since": "January 2026",
    }
    stats = {"total_spent": 7500, "transaction_count": 8, "top_category": "Shopping"}
    transactions = [
        {"date": "24 Dec 2026", "description": "Groceries", "category": "Food", "amount": 1200},
        {"date": "21 Dec 2026", "description": "Miscellaneous", "category": "Other", "amount": 150},
        {"date": "18 Dec 2026", "description": "Clothes", "category": "Shopping", "amount": 2200},
        {"date": "14 Dec 2026", "description": "Movie tickets", "category": "Entertainment", "amount": 600},
        {"date": "11 Dec 2026", "description": "Pharmacy", "category": "Health", "amount": 450},
        {"date": "08 Dec 2026", "description": "Electricity bill", "category": "Bills", "amount": 1850},
        {"date": "04 Dec 2026", "description": "Fuel", "category": "Transport", "amount": 800},
        {"date": "01 Dec 2026", "description": "Lunch", "category": "Food", "amount": 250},
    ]
    categories = [
        {"name": "Shopping", "total": 2200},
        {"name": "Bills", "total": 1850},
        {"name": "Food", "total": 1450},
        {"name": "Transport", "total": 800},
        {"name": "Entertainment", "total": 600},
        {"name": "Health", "total": 450},
        {"name": "Other", "total": 150},
    ]

    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        transactions=transactions,
        categories=categories,
    )


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #


@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
