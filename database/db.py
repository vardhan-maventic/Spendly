"""SQLite helpers for Spendly."""

import os
import sqlite3
from datetime import date

from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "expense_tracker.db",
)


def get_db():
    """Return a new connection. The caller is responsible for closing it."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create the tables if they do not exist yet."""
    conn = get_db()
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    name          TEXT NOT NULL,
                    email         TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at    TEXT DEFAULT (datetime('now'))
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS expenses (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id     INTEGER NOT NULL REFERENCES users(id),
                    amount      REAL NOT NULL,
                    category    TEXT NOT NULL,
                    date        TEXT NOT NULL,
                    description TEXT,
                    created_at  TEXT DEFAULT (datetime('now'))
                )
                """
            )
    finally:
        conn.close()


def create_user(name, email, password):
    """Insert a user and return the new id, or None if the email is taken."""
    password_hash = generate_password_hash(password)

    conn = get_db()
    try:
        with conn:
            return conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, password_hash),
            ).lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def get_user_by_email(email):
    """Return the user row for this email, or None if there is no such user."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email, password_hash FROM users WHERE email = ?",
            (email,),
        ).fetchone()
    finally:
        conn.close()


def get_user_by_id(user_id):
    """Return the user's profile row, or None if there is no such user."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()


def create_expense(user_id, amount, category, date, description):
    """Insert an expense for the user and return the new id."""
    conn = get_db()
    try:
        with conn:
            return conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, amount, category, date, description),
            ).lastrowid
    finally:
        conn.close()


def get_recent_expenses(user_id, limit=10, date_from=None, date_to=None):
    """Return the user's latest expenses, newest first.

    date_from and date_to are optional inclusive YYYY-MM-DD bounds.
    """
    conn = get_db()
    try:
        return conn.execute(
            "SELECT date, description, category, amount FROM expenses "
            "WHERE user_id = ? "
            "AND (? IS NULL OR substr(date, 1, 10) >= ?) "
            "AND (? IS NULL OR substr(date, 1, 10) <= ?) "
            "ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, date_from, date_from, date_to, date_to, limit),
        ).fetchall()
    finally:
        conn.close()


def get_expense_summary(user_id, date_from=None, date_to=None):
    """Return the total spent and the number of expenses for the user.

    date_from and date_to are optional inclusive YYYY-MM-DD bounds.
    """
    conn = get_db()
    try:
        return conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total_spent, "
            "COUNT(*) AS transaction_count FROM expenses "
            "WHERE user_id = ? "
            "AND (? IS NULL OR substr(date, 1, 10) >= ?) "
            "AND (? IS NULL OR substr(date, 1, 10) <= ?)",
            (user_id, date_from, date_from, date_to, date_to),
        ).fetchone()
    finally:
        conn.close()


def get_category_totals(user_id, date_from=None, date_to=None):
    """Return the user's total per category, largest first.

    date_from and date_to are optional inclusive YYYY-MM-DD bounds.
    """
    conn = get_db()
    try:
        return conn.execute(
            "SELECT category AS name, SUM(amount) AS total FROM expenses "
            "WHERE user_id = ? "
            "AND (? IS NULL OR substr(date, 1, 10) >= ?) "
            "AND (? IS NULL OR substr(date, 1, 10) <= ?) "
            "GROUP BY category ORDER BY total DESC, name",
            (user_id, date_from, date_from, date_to, date_to),
        ).fetchall()
    finally:
        conn.close()


def seed_db():
    """Insert the demo user and sample expenses into an empty database."""
    samples = [
        ("Food", 250.0, "Lunch"),
        ("Transport", 800.0, "Fuel"),
        ("Bills", 1850.0, "Electricity bill"),
        ("Health", 450.0, "Pharmacy"),
        ("Entertainment", 600.0, "Movie tickets"),
        ("Shopping", 2200.0, "Clothes"),
        ("Other", 150.0, "Miscellaneous"),
        ("Food", 1200.0, "Groceries"),
    ]

    conn = get_db()
    try:
        with conn:
            if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
                return

            user_id = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Demo User", "demo@spendly.com", generate_password_hash("demo123")),
            ).lastrowid

            # Spread dates from the 1st of this month to today, never ahead.
            today = date.today()
            last = len(samples) - 1
            expenses = [
                (
                    user_id,
                    amount,
                    category,
                    today.replace(day=1 + i * (today.day - 1) // last).isoformat(),
                    description,
                )
                for i, (category, amount, description) in enumerate(samples)
            ]
            conn.executemany(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                expenses,
            )
    finally:
        conn.close()
