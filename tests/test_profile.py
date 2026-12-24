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
