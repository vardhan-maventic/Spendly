"""Tests for spec 07: Add Expense."""
import re
from datetime import date, timedelta
from html.parser import HTMLParser

import pytest

from database import db
from tests.test_profile import (
    DEMO,
    PASSWORD,
    category_section,
    parse,
    profile_page,
    run_sql,
    sign_in_new_user,
    text_chunks,
    value,
)

URL = "/expenses/add"
CATEGORIES = [
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
]
TODAY = date.today().isoformat()
TOMORROW = (date.today() + timedelta(days=1)).isoformat()


class AddFormParser(HTMLParser):
    """Collects the form, its fields, the select options and any buttons."""

    def __init__(self):
        super().__init__()
        self.forms = []
        self.fields = {}
        self.options = []
        self.buttons = []
        self._in_select = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.forms.append(attrs)
        elif tag == "input":
            if attrs.get("type") == "submit":
                self.buttons.append(attrs)
            self.fields[attrs.get("name")] = {"tag": tag, **attrs}
        elif tag == "select":
            self._in_select = True
            self.fields[attrs.get("name")] = {"tag": tag, **attrs}
        elif tag == "option" and self._in_select:
            self.options.append(attrs)
        elif tag == "button":
            self.buttons.append(attrs)

    def handle_endtag(self, tag):
        if tag == "select":
            self._in_select = False


def parse_form(page):
    parser = AddFormParser()
    parser.feed(page)
    return parser


def form_page(client):
    response = client.get(URL)
    assert response.status_code == 200
    return response.get_data(as_text=True)


def csrf_token(client):
    return parse_form(form_page(client)).fields["csrf_token"]["value"]


def valid_form(**changes):
    return {
        "amount": "12.50",
        "category": "Health",
        "date": TODAY,
        "description": "Pharmacy",
        **changes,
    }


def submit(client, **changes):
    token = csrf_token(client)
    return client.post(URL, data={**valid_form(**changes), "csrf_token": token})


def all_expenses():
    conn = db.get_db()
    try:
        rows = conn.execute("SELECT * FROM expenses ORDER BY id").fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def expenses_of(user_id):
    return [row for row in all_expenses() if row["user_id"] == user_id]


def assert_redirects_to_login(response):
    assert response.status_code == 302
    assert response.location == "/login"


def assert_rejected(client, response, before):
    """Status 200, the form again with one new message, and nothing saved."""
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "csrf_token" in parse_form(page).fields
    assert all_expenses() == before
    # The spec gives no wording, so require one text a fresh form lacks.
    new_text = set(text_chunks(page)) - set(text_chunks(form_page(client)))
    assert len(new_text) == 1, new_text


def selected_category(form):
    return [o.get("value") for o in form.options if "selected" in o]


@pytest.fixture
def user_id(client):
    return sign_in_new_user(client)


# Access


def test_signed_out_get_redirects_to_login(client):
    assert_redirects_to_login(client.get(URL))


def test_signed_out_post_redirects_to_login_and_saves_nothing(client):
    before = all_expenses()

    response = client.post(URL, data=valid_form(csrf_token="anything"))

    assert_redirects_to_login(response)
    assert all_expenses() == before


def test_get_for_a_deleted_user_clears_the_session(client, user_id):
    run_sql("DELETE FROM users WHERE id = ?", (user_id,))

    response = client.get(URL)

    assert_redirects_to_login(response)
    with client.session_transaction() as session:
        assert "user_id" not in session


def test_post_for_a_deleted_user_clears_the_session(client, user_id):
    token = csrf_token(client)
    run_sql("DELETE FROM users WHERE id = ?", (user_id,))
    before = all_expenses()

    response = client.post(URL, data=valid_form(csrf_token=token))

    assert_redirects_to_login(response)
    assert all_expenses() == before
    with client.session_transaction() as session:
        assert "user_id" not in session


# The form


def test_form_posts_to_the_add_expense_url(client, user_id):
    forms = parse_form(form_page(client)).forms

    posting = [f for f in forms if f.get("method", "").lower() == "post"]
    assert [f.get("action") for f in posting] == [URL]


def test_amount_field_is_a_required_positive_number_input(client, user_id):
    amount = parse_form(form_page(client)).fields["amount"]

    assert amount["type"] == "number"
    assert amount["step"] == "0.01"
    assert amount["min"] == "0.01"
    assert "required" in amount


def test_category_is_a_required_select(client, user_id):
    category = parse_form(form_page(client)).fields["category"]

    assert category["tag"] == "select"
    assert "required" in category


def test_category_offers_a_placeholder_and_the_seven_categories(
    client, user_id
):
    options = parse_form(form_page(client)).options

    assert [o.get("value") for o in options] == ["", *CATEGORIES]


def test_date_field_is_required_and_defaults_to_today(client, user_id):
    field = parse_form(form_page(client)).fields["date"]

    assert field["type"] == "date"
    assert field["value"] == TODAY
    assert "required" in field


def test_description_is_an_optional_text_input_capped_at_200(client, user_id):
    field = parse_form(form_page(client)).fields["description"]

    assert field.get("type", "text") == "text"
    assert field["maxlength"] == "200"
    assert "required" not in field


def test_form_starts_empty_apart_from_the_date(client, user_id):
    form = parse_form(form_page(client))

    assert not form.fields["amount"].get("value")
    assert not form.fields["description"].get("value")
    assert selected_category(form) in ([], [""])


def test_form_carries_a_hidden_csrf_token(client, user_id):
    field = parse_form(form_page(client)).fields["csrf_token"]

    assert field["type"] == "hidden"
    assert field["value"]


def test_form_has_a_submit_button(client, user_id):
    buttons = parse_form(form_page(client)).buttons

    assert any(b.get("type", "submit") == "submit" for b in buttons)


def test_form_links_back_to_the_profile(client, user_id):
    links = parse(form_page(client)).links

    assert links["Back to profile"] == "/profile"


def test_form_page_uses_the_shared_layout(client, user_id):
    assert 'href="/logout"' in form_page(client)


def test_form_page_has_no_inline_styles(client, user_id):
    assert not re.search(r"<style\b|\sstyle\s*=", form_page(client))


def test_add_expense_stylesheet_has_no_hex_colours(client):
    response = client.get("/static/css/add-expense.css")

    # The stylesheet is optional, so a missing file is acceptable.
    assert response.status_code in (200, 404)
    if response.status_code == 200:
        css = response.get_data(as_text=True)
        assert not re.findall(r":[^;{}]*#[0-9a-fA-F]{3,8}\b", css)


def test_each_session_gets_its_own_csrf_token(app):
    first, second = app.test_client(), app.test_client()
    first.post("/login", data=DEMO)
    second.post("/login", data=DEMO)

    assert csrf_token(first) != csrf_token(second)


# Profile link and success message


def test_profile_of_a_new_user_links_to_the_form(client, user_id):
    links = parse(profile_page(client)).links

    assert links["Add expense"] == URL
    assert client.get(links["Add expense"]).status_code == 200


@pytest.mark.parametrize(
    "path", ["/profile", "/profile?from=2000-01-01&to=2000-01-31"]
)
def test_profile_with_expenses_links_to_the_form(client, path):
    client.post("/login", data=DEMO)

    links = parse(profile_page(client, path)).links

    assert links["Add expense"] == URL


def test_valid_expense_redirects_to_the_profile(client, user_id):
    response = submit(client)

    assert response.status_code == 302
    assert response.location == "/profile?added=1"


def test_profile_after_adding_shows_the_success_message(client, user_id):
    response = submit(client)

    page = profile_page(client, response.location)

    assert "Expense added." in page


def test_profile_without_added_has_no_success_message(client, user_id):
    assert "Expense added." not in profile_page(client)


# Saving


def test_valid_expense_is_saved_with_the_entered_values(client, user_id):
    submit(client, date="2026-03-15")

    rows = expenses_of(user_id)
    assert len(rows) == 1
    assert rows[0]["amount"] == 12.5
    assert rows[0]["category"] == "Health"
    assert rows[0]["date"] == "2026-03-15"
    assert rows[0]["description"] == "Pharmacy"


@pytest.mark.parametrize("category", CATEGORIES)
def test_every_listed_category_is_accepted(client, user_id, category):
    response = submit(client, category=category)

    assert response.status_code == 302
    assert [r["category"] for r in expenses_of(user_id)] == [category]


@pytest.mark.parametrize(
    "amount", ["0.01", "5", "99.9", "9999999.99", "10000000"]
)
def test_amount_within_the_limits_is_accepted(client, user_id, amount):
    response = submit(client, amount=amount)

    assert response.status_code == 302
    assert [r["amount"] for r in expenses_of(user_id)] == [float(amount)]


def test_past_date_is_accepted(client, user_id):
    response = submit(client, date="2000-02-29")

    assert response.status_code == 302
    assert [r["date"] for r in expenses_of(user_id)] == ["2000-02-29"]


def test_description_is_trimmed(client, user_id):
    submit(client, description="  Bus pass  ")

    assert expenses_of(user_id)[0]["description"] == "Bus pass"


def test_description_of_200_characters_is_accepted(client, user_id):
    response = submit(client, description="x" * 200)

    assert response.status_code == 302
    assert expenses_of(user_id)[0]["description"] == "x" * 200


def test_description_length_is_checked_after_trimming(client, user_id):
    response = submit(client, description=f"   {'x' * 200}   ")

    assert response.status_code == 302
    assert expenses_of(user_id)[0]["description"] == "x" * 200


@pytest.mark.parametrize("description", ["", "   "])
def test_empty_description_is_stored_as_null(client, user_id, description):
    response = submit(client, description=description)

    assert response.status_code == 302
    assert expenses_of(user_id)[0]["description"] is None


def test_omitted_description_is_stored_as_null(client, user_id):
    data = valid_form(csrf_token=csrf_token(client))
    del data["description"]

    response = client.post(URL, data=data)

    assert response.status_code == 302
    assert expenses_of(user_id)[0]["description"] is None


def test_expense_without_description_displays_without_none(client, user_id):
    submit(client, description="")

    page = profile_page(client)

    assert "<td></td>" in page
    assert "None" not in text_chunks(page)


def test_sql_in_the_description_is_stored_as_text(client, user_id):
    text = "x'); DROP TABLE expenses; --"

    submit(client, description=text)

    assert expenses_of(user_id)[0]["description"] == text


def test_markup_in_the_description_is_escaped_on_the_profile(client, user_id):
    submit(client, description="<script>alert(1)</script>")

    page = profile_page(client)

    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


# Effect on the profile


def test_new_expense_raises_the_total_and_count(client):
    client.post("/login", data=DEMO)

    submit(client, amount="100")
    page = profile_page(client)

    assert value("₹7,600.00") in page
    assert value(9) in page


def test_new_expense_appears_in_the_category_breakdown(client, user_id):
    submit(client, category="Entertainment")

    categories = category_section(profile_page(client))

    assert "<span>Entertainment</span>" in categories
    assert categories.count("<progress") == 1


def test_expense_dated_today_appears_in_recent_transactions(client):
    client.post("/login", data=DEMO)

    submit(client, description="Added just now")

    assert "<td>Added just now</td>" in profile_page(client)


# Invalid input


@pytest.mark.parametrize(
    "amount",
    [
        "",
        "   ",
        "0",
        "0.00",
        "-5",
        "abc",
        "12,50",
        "nan",
        "NaN",
        "inf",
        "-inf",
        "Infinity",
        "1e309",
        "10000000.01",
        "10000001",
        "1.234",
        "0.001",
    ],
)
def test_bad_amount_is_rejected(client, user_id, amount):
    before = all_expenses()

    response = submit(client, amount=amount)

    assert_rejected(client, response, before)


@pytest.mark.parametrize(
    "category", ["", "Rent", "food", "FOOD", "Food ", "Food,Bills"]
)
def test_category_outside_the_list_is_rejected(client, user_id, category):
    before = all_expenses()

    response = submit(client, category=category)

    assert_rejected(client, response, before)


@pytest.mark.parametrize(
    "day",
    [
        "",
        "abc",
        "20260115",
        "15-01-2026",
        "2026/01/15",
        "2026-02-30",
        "2025-02-29",
        "2026-13-01",
        "2026-01-15T10:00",
        TOMORROW,
        "9999-12-31",
    ],
)
def test_bad_or_future_date_is_rejected(client, user_id, day):
    before = all_expenses()

    response = submit(client, date=day)

    assert_rejected(client, response, before)


def test_description_over_200_characters_is_rejected(client, user_id):
    before = all_expenses()

    response = submit(client, description="x" * 201)

    assert_rejected(client, response, before)


@pytest.mark.parametrize("field", ["amount", "category", "date"])
def test_missing_required_field_is_rejected(client, user_id, field):
    data = valid_form(csrf_token=csrf_token(client))
    del data[field]
    before = all_expenses()

    response = client.post(URL, data=data)

    assert_rejected(client, response, before)


def test_several_bad_fields_give_one_error_message(client, user_id):
    before = all_expenses()

    response = submit(
        client, amount="-1", category="Rent", date="abc", description="x" * 201
    )

    assert_rejected(client, response, before)


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": "-5"},
        {"amount": "abc"},
        {"date": TOMORROW},
        {"date": "2026-02-30"},
        {"description": "x" * 201},
    ],
)
def test_entered_values_are_kept_after_an_error(client, user_id, changes):
    entered = valid_form(**{"date": "2026-03-15", **changes})

    response = submit(client, **entered)

    form = parse_form(response.get_data(as_text=True))
    for name in ("amount", "date", "description"):
        assert form.fields[name].get("value") == entered[name], name
    assert selected_category(form) == [entered["category"]]


def test_other_values_are_kept_after_a_bad_category(client, user_id):
    response = submit(client, category="Rent", date="2026-03-15")

    form = parse_form(response.get_data(as_text=True))
    assert form.fields["amount"].get("value") == "12.50"
    assert form.fields["date"].get("value") == "2026-03-15"
    assert form.fields["description"].get("value") == "Pharmacy"


# CSRF


@pytest.mark.parametrize(
    "extra",
    [
        {},
        {"csrf_token": ""},
        {"csrf_token": "wrong-token"},
        {"csrf_token": "wr\u00f6ng-token"},
    ],
    ids=["missing", "empty", "wrong", "non-ascii"],
)
def test_bad_csrf_token_returns_400_and_saves_nothing(client, user_id, extra):
    csrf_token(client)
    before = all_expenses()

    response = client.post(URL, data={**valid_form(), **extra})

    assert response.status_code == 400
    assert all_expenses() == before


@pytest.mark.parametrize("extra", [{}, {"csrf_token": ""}])
def test_post_before_any_token_was_issued_returns_400(client, user_id, extra):
    before = all_expenses()

    response = client.post(URL, data={**valid_form(), **extra})

    assert response.status_code == 400
    assert all_expenses() == before


def test_csrf_token_from_another_session_returns_400(app, client, user_id):
    other = app.test_client()
    other.post("/login", data=DEMO)
    other_token = csrf_token(other)
    csrf_token(client)
    before = all_expenses()

    response = client.post(URL, data=valid_form(csrf_token=other_token))

    assert response.status_code == 400
    assert all_expenses() == before


# Isolation between users


def test_new_expense_never_appears_for_another_user(client, user_id):
    submit(client, description="Private purchase")
    client.get("/logout")
    client.post("/login", data=DEMO)

    page = profile_page(client)

    assert "Private purchase" not in page
    assert value("₹7,500.00") in page
    assert value(8) in page


def test_user_id_in_the_request_is_ignored(client):
    other_id = db.create_user("Other Person", "other@example.com", PASSWORD)
    user_id = sign_in_new_user(client)
    token = csrf_token(client)

    response = client.post(
        f"{URL}?user_id={other_id}",
        data=valid_form(csrf_token=token, user_id=str(other_id)),
    )

    assert response.status_code == 302
    assert len(expenses_of(user_id)) == 1
    assert expenses_of(other_id) == []


# Database helper


def test_create_expense_inserts_one_row_and_returns_its_id(app):
    owner = db.create_user("Helper User", "helper@example.com", PASSWORD)
    before = all_expenses()

    new_id = db.create_expense(owner, 42.5, "Bills", "2026-03-15", None)

    added = [row for row in all_expenses() if row not in before]
    assert len(added) == 1
    assert added[0]["id"] == new_id
    assert added[0]["user_id"] == owner
    assert added[0]["amount"] == 42.5
    assert added[0]["category"] == "Bills"
    assert added[0]["date"] == "2026-03-15"
    assert added[0]["description"] is None
