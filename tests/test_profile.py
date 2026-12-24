import re
from html import unescape
from html.parser import HTMLParser

import pytest

from database import db

DEMO = {"email": "demo@spendly.com", "password": "demo123"}
PASSWORD = "password123"


def sign_in_new_user(client, name="Asha Rao", email="asha@example.com"):
    user_id = db.create_user(name, email, PASSWORD)
    client.post("/login", data={"email": email, "password": PASSWORD})
    return user_id


def run_sql(sql, params):
    conn = db.get_db()
    try:
        with conn:
            conn.execute(sql, params)
    finally:
        conn.close()


def add_expense(user_id, amount, day, description="Item", category="Food"):
    run_sql(
        "INSERT INTO expenses (user_id, amount, category, date, description) "
        "VALUES (?, ?, ?, ?, ?)",
        (user_id, amount, category, day, description),
    )


def profile_page(client, path="/profile"):
    response = client.get(path)
    assert response.status_code == 200
    return response.get_data(as_text=True)


def value(text):
    return f'<p class="profile-value">{text}</p>'


def test_signed_out_visitor_is_sent_to_login(client):
    response = client.get("/profile")

    assert response.status_code == 302
    assert response.location == "/login"


def test_login_lands_on_the_profile(client):
    response = client.post("/login", data=DEMO, follow_redirects=True)

    assert response.status_code == 200
    assert response.request.path == "/profile"


def test_profile_shows_every_section(client):
    client.post("/login", data=DEMO)

    page = profile_page(client)

    assert "demo@spendly.com" in page
    assert "Recent transactions" in page
    assert "Spending by category" in page
    assert value("₹7,500.00") in page
    assert value(8) in page
    assert value("Shopping") in page
    assert page.count('class="profile-badge"') == 8
    assert page.count("<progress") == 7
    assert 'href="/logout"' in page


def test_user_card_comes_from_the_database(client):
    run_sql(
        "UPDATE users SET created_at = ? WHERE email = ?",
        ("2024-03-15 10:00:00", DEMO["email"]),
    )
    client.post("/login", data=DEMO)

    page = profile_page(client)

    assert '<h1 class="profile-name">Demo User</h1>' in page
    assert "Member since March 2024" in page
    assert ">DU</div>" in page


def test_transactions_are_newest_first(client):
    user_id = sign_in_new_user(client)
    add_expense(user_id, 10, "2026-12-24", "Newest")
    add_expense(user_id, 10, "2026-12-01", "Oldest")
    add_expense(user_id, 10, "2026-12-10", "Added first")
    add_expense(user_id, 10, "2026-12-10", "Added second")

    page = profile_page(client)

    order = ["Newest", "Added second", "Added first", "Oldest"]
    positions = [page.index(f"<td>{name}</td>") for name in order]
    assert positions == sorted(positions)
    assert "<td>24 Dec 2026</td>" in page


def test_new_user_sees_empty_states(client):
    client.post(
        "/register",
        data={"name": "New Person", "email": "new@example.com", "password": PASSWORD},
    )
    client.post("/login", data={"email": "new@example.com", "password": PASSWORD})

    page = profile_page(client)

    assert '<h1 class="profile-name">New Person</h1>' in page
    assert "new@example.com" in page
    assert value("₹0.00") in page
    assert value(0) in page
    assert value("—") in page
    assert "No transactions yet." in page
    assert "No spending to show yet." in page
    assert "<table" not in page
    assert "<progress" not in page
    assert "profile-badge" not in page


def test_users_only_see_their_own_expenses(client):
    other_id = db.create_user("Other Person", "other@example.com", PASSWORD)
    add_expense(other_id, 999, "2026-12-05", "Someone else's")
    user_id = sign_in_new_user(client)
    add_expense(user_id, 40, "2026-12-05", "Mine")

    page = profile_page(client, f"/profile?user_id={other_id}")

    assert "<td>Mine</td>" in page
    assert value("₹40.00") in page
    assert value(1) in page
    assert "Someone else" not in page
    assert "999" not in page


def test_stats_cover_more_than_the_ten_rows_shown(client):
    user_id = sign_in_new_user(client)
    add_expense(user_id, 5, "2026-11-01", "Oldest", "Health")
    for day in range(1, 12):
        add_expense(user_id, 100, f"2026-12-{day:02d}")

    page = profile_page(client)

    assert page.count('class="profile-badge"') == 10
    assert "<td>Oldest</td>" not in page
    assert value(12) in page
    assert value("₹1,105.00") in page
    assert "<span>Health</span>" in page


def test_session_for_a_deleted_user_is_cleared(client):
    user_id = sign_in_new_user(client)
    run_sql("DELETE FROM users WHERE id = ?", (user_id,))

    response = client.get("/profile")

    assert response.status_code == 302
    assert response.location == "/login"
    with client.session_transaction() as session:
        assert "user_id" not in session
    assert client.get("/login").status_code == 200


def test_initials_use_the_first_and_last_words(client):
    sign_in_new_user(client, name="mary jane watson")

    assert ">MW</div>" in profile_page(client)


def test_one_word_name_gives_one_initial(client):
    sign_in_new_user(client, name="cher")

    assert ">C</div>" in profile_page(client)


def test_missing_values_do_not_break_the_page(client):
    user_id = sign_in_new_user(client)
    run_sql("UPDATE users SET created_at = NULL WHERE id = ?", (user_id,))
    add_expense(user_id, 10, "2026-12-05", None)

    page = profile_page(client)

    assert "Member since —" in page
    assert "<td></td>" in page
    assert "<td>None</td>" not in page


def test_equal_category_totals_are_ordered_by_name(client):
    user_id = sign_in_new_user(client)
    add_expense(user_id, 50, "2026-12-05", category="Transport")
    add_expense(user_id, 50, "2026-12-05", category="Bills")

    page = profile_page(client)

    assert page.index("<span>Bills</span>") < page.index("<span>Transport</span>")
    assert value("Bills") in page


# Date filter (spec 06)

RANGE_ROWS = [
    (1000, "2026-03-09", "DayBeforeFrom", "Health"),
    (10, "2026-03-10", "OnFrom", "Transport"),
    (20, "2026-03-15", "Middle", "Food"),
    (30, "2026-03-20", "OnTo", "Bills"),
    (2000, "2026-03-21", "DayAfterTo", "Shopping"),
]
ALL_NAMES = {row[2] for row in RANGE_ROWS}


class FilterFormParser(HTMLParser):
    """Collects the forms, date inputs and links on a page."""

    def __init__(self):
        super().__init__()
        self.forms = []
        self.inputs = {}
        self.links = {}
        self._href = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.forms.append(attrs)
        elif tag == "input" and attrs.get("name") in ("from", "to"):
            self.inputs[attrs["name"]] = attrs
        elif tag == "a":
            self._href = attrs.get("href")

    def handle_data(self, data):
        if self._href is not None and data.strip():
            self.links[data.strip()] = self._href

    def handle_endtag(self, tag):
        if tag == "a":
            self._href = None


def parse(page):
    parser = FilterFormParser()
    parser.feed(page)
    return parser


def input_values(page):
    inputs = parse(page).inputs
    return {name: inputs[name].get("value") or "" for name in ("from", "to")}


def text_chunks(page):
    """The page's visible text, one entry per run between tags."""
    chunks = (unescape(c).strip() for c in re.split(r"<[^>]*>", page))
    return [c for c in chunks if c]


def category_section(page):
    return page.split("Spending by category", 1)[1]


def shown_names(page):
    return {name for name in ALL_NAMES if f"<td>{name}</td>" in page}


def user_with_range_rows(client):
    user_id = sign_in_new_user(client)
    for amount, day, description, category in RANGE_ROWS:
        add_expense(user_id, amount, day, description, category)
    return user_id


def assert_unfiltered(page):
    assert shown_names(page) == ALL_NAMES
    assert value("₹3,060.00") in page
    assert value(5) in page
    assert value("Shopping") in page
    assert page.count("<progress") == 5


@pytest.mark.parametrize("path", ["/profile", "/profile?from=&to="])
def test_no_bounds_shows_all_expenses_and_empty_inputs(client, path):
    user_with_range_rows(client)

    page = profile_page(client, path)

    assert_unfiltered(page)
    assert input_values(page) == {"from": "", "to": ""}


def test_range_updates_stats_table_and_categories_together(client):
    user_with_range_rows(client)

    page = profile_page(client, "/profile?from=2026-03-10&to=2026-03-20")

    assert shown_names(page) == {"OnFrom", "Middle", "OnTo"}
    assert value("₹60.00") in page
    assert value(3) in page
    assert value("Bills") in page
    categories = category_section(page)
    assert page.count("<progress") == 3
    for name in ("Transport", "Food", "Bills"):
        assert f"<span>{name}</span>" in categories
    for name in ("Health", "Shopping"):
        assert f"<span>{name}</span>" not in categories


@pytest.mark.parametrize(
    "day, name, total",
    [("2026-03-10", "OnFrom", "₹10.00"), ("2026-03-20", "OnTo", "₹30.00")],
)
def test_single_day_range_includes_that_day(client, day, name, total):
    user_with_range_rows(client)

    page = profile_page(client, f"/profile?from={day}&to={day}")

    assert shown_names(page) == {name}
    assert value(total) in page
    assert value(1) in page


@pytest.mark.parametrize("query", ["from=2026-03-20", "from=2026-03-20&to="])
def test_only_from_includes_that_day_and_later(client, query):
    user_with_range_rows(client)

    page = profile_page(client, f"/profile?{query}")

    assert shown_names(page) == {"OnTo", "DayAfterTo"}
    assert value("₹2,030.00") in page
    assert value(2) in page
    assert value("Shopping") in page
    assert page.count("<progress") == 2


@pytest.mark.parametrize("query", ["to=2026-03-10", "from=&to=2026-03-10"])
def test_only_to_includes_that_day_and_earlier(client, query):
    user_with_range_rows(client)

    page = profile_page(client, f"/profile?{query}")

    assert shown_names(page) == {"DayBeforeFrom", "OnFrom"}
    assert value("₹1,010.00") in page
    assert value(2) in page
    assert value("Health") in page
    assert page.count("<progress") == 2


@pytest.mark.parametrize(
    "date_from, date_to",
    [
        ("2026-03-10", "2026-03-20"),
        ("2026-03-10", ""),
        ("", "2026-03-20"),
    ],
)
def test_chosen_dates_stay_in_the_inputs(client, date_from, date_to):
    user_with_range_rows(client)

    page = profile_page(client, f"/profile?from={date_from}&to={date_to}")

    assert input_values(page) == {"from": date_from, "to": date_to}


def test_filter_form_is_a_get_form_with_labelled_date_inputs(client):
    user_with_range_rows(client)

    page = profile_page(client)

    parsed = parse(page)
    forms = [f for f in parsed.forms if f.get("action") == "/profile"]
    assert len(forms) == 1
    assert forms[0].get("method", "get").lower() == "get"
    assert parsed.inputs["from"]["type"] == "date"
    assert parsed.inputs["to"]["type"] == "date"
    assert {"From", "To", "Apply"} <= set(text_chunks(page))
    assert parsed.links["Clear"] == "/profile"


def test_filter_form_sits_between_user_card_and_stats(client):
    user_with_range_rows(client)

    page = profile_page(client)

    form = page.index('name="from"')
    assert page.index('class="profile-name"') < form
    assert form < page.index('class="profile-value"')


def test_clear_link_returns_to_unfiltered_page(client):
    user_with_range_rows(client)
    filtered = profile_page(client, "/profile?from=2026-03-10&to=2026-03-20")

    page = profile_page(client, parse(filtered).links["Clear"])

    assert_unfiltered(page)
    assert input_values(page) == {"from": "", "to": ""}


def test_range_with_no_expenses_shows_zeroed_figures(client):
    user_with_range_rows(client)

    page = profile_page(client, "/profile?from=2025-01-01&to=2025-01-31")

    assert value("₹0.00") in page
    assert value(0) in page
    assert value("—") in page
    assert "<table" not in page
    assert "<progress" not in page


def test_range_with_no_expenses_shows_both_filtered_messages(client):
    user_with_range_rows(client)

    page = profile_page(client, "/profile?from=2025-01-01&to=2025-01-31")

    messages = [c for c in text_chunks(page) if "selected dates" in c.lower()]
    assert len(messages) == 2
    assert "No transactions yet." not in page
    assert "No spending to show yet." not in page


@pytest.mark.parametrize(
    "query",
    [
        "from=2026-03-20&to=2026-03-10",
        "from=abc",
        "to=abc",
        "from=20260101",
        "to=20260101",
        "from=2026-02-30",
        "to=2026-02-30",
        "from=2026-03-10&to=abc",
        "from=abc&to=2026-03-20",
    ],
)
def test_rejected_input_shows_error_and_unfiltered_page(client, query):
    user_with_range_rows(client)
    normal_text = set(text_chunks(profile_page(client)))

    page = profile_page(client, f"/profile?{query}")

    assert_unfiltered(page)
    # The spec gives no wording, so require some text a normal page lacks.
    assert set(text_chunks(page)) - normal_text


@pytest.mark.parametrize(
    "query",
    ["from=2026-01-01", "from=2026-01-01&to=2026-01-31", "from=abc"],
)
def test_signed_out_filtered_visit_redirects_to_login(client, query):
    response = client.get(f"/profile?{query}")

    assert response.status_code == 302
    assert response.location == "/login"


@pytest.mark.parametrize(
    "query",
    [
        "from=2026-03-01&to=2026-03-31",
        "from=2026-03-01",
        "to=2026-03-31",
        "from=abc",
    ],
)
def test_filtered_page_never_shows_another_users_expenses(client, query):
    other_id = db.create_user("Other Person", "other@example.com", PASSWORD)
    add_expense(other_id, 999, "2026-03-15", "NotMine", "Health")
    user_id = sign_in_new_user(client)
    add_expense(user_id, 40, "2026-03-15", "Mine")

    page = profile_page(client, f"/profile?{query}&user_id={other_id}")

    assert "<td>Mine</td>" in page
    assert "NotMine" not in page
    assert value("₹40.00") in page
    assert value(1) in page
    assert "<span>Health</span>" not in page


def test_range_holding_only_another_users_expenses_is_empty(client):
    other_id = db.create_user("Other Person", "other@example.com", PASSWORD)
    add_expense(other_id, 999, "2026-03-15", "NotMine")
    user_id = sign_in_new_user(client)
    add_expense(user_id, 40, "2026-05-15", "Mine")

    page = profile_page(client, "/profile?from=2026-03-01&to=2026-03-31")

    assert "NotMine" not in page
    assert "<td>Mine</td>" not in page
    assert value("₹0.00") in page
    assert value(0) in page


def test_range_stats_cover_more_than_the_ten_rows_shown(client):
    user_id = sign_in_new_user(client)
    add_expense(user_id, 5, "2026-03-01", "OldestInRange", "Health")
    for day in range(2, 13):
        add_expense(user_id, 100, f"2026-03-{day:02d}", f"Row{day:02d}")
    add_expense(user_id, 7000, "2026-02-28", "TooEarly", "Bills")
    add_expense(user_id, 8000, "2026-04-01", "TooLate", "Shopping")

    page = profile_page(client, "/profile?from=2026-03-01&to=2026-03-31")

    assert page.count('class="profile-badge"') == 10
    for day in range(3, 13):
        assert f"<td>Row{day:02d}</td>" in page
    for name in ("OldestInRange", "Row02", "TooEarly", "TooLate"):
        assert f"<td>{name}</td>" not in page
    assert value(12) in page
    assert value("₹1,105.00") in page
    assert "<span>Health</span>" in category_section(page)
    assert page.count("<progress") == 2


@pytest.mark.parametrize(
    "query", ["", "?from=2026-03-10&to=2026-03-20", "?from=abc"]
)
def test_profile_page_has_no_inline_styles(client, query):
    user_with_range_rows(client)

    page = profile_page(client, f"/profile{query}")

    assert not re.search(r"<style\b|\sstyle\s*=", page)


def test_profile_stylesheet_has_no_hex_colours(client):
    response = client.get("/static/css/profile.css")

    assert response.status_code == 200
    css = response.get_data(as_text=True)
    assert not re.findall(r":[^;{}]*#[0-9a-fA-F]{3,8}\b", css)
