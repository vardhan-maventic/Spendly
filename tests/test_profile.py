DEMO = {"email": "demo@spendly.com", "password": "demo123"}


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

    page = client.get("/profile").get_data(as_text=True)

    assert "demo@spendly.com" in page
    assert "Member since" in page
    assert "₹7,500.00" in page
    assert "Recent transactions" in page
    assert "Spending by category" in page
    assert page.count('class="profile-badge"') == 8
    assert page.count("<progress") == 7
    assert 'href="/logout"' in page
