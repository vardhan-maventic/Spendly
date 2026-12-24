import pytest

DEMO = {"email": "demo@spendly.com", "password": "demo123"}
ERROR = b"Invalid email or password."


def session_data(client):
    with client.session_transaction() as session:
        return dict(session)


def test_login_form_renders(client):
    response = client.get("/login")

    assert response.status_code == 200
    assert b'name="password"' in response.data


def test_demo_user_can_sign_in(client):
    response = client.post("/login", data=DEMO)

    assert response.status_code == 302
    assert response.location == "/profile"
    assert session_data(client) == {"user_id": 1, "user_name": "Demo User"}


def test_login_discards_the_old_session(client):
    with client.session_transaction() as session:
        session["leftover"] = "stale"

    client.post("/login", data=DEMO)

    assert "leftover" not in session_data(client)


def test_email_is_trimmed_and_case_insensitive(client):
    client.post("/login", data={**DEMO, "email": "  DEMO@Spendly.COM "})

    assert session_data(client)["user_id"] == 1


def test_newly_registered_user_can_sign_in(client):
    account = {"email": "asha@example.com", "password": "password123"}
    client.post("/register", data={"name": "Asha", **account})

    client.post("/login", data=account)

    assert session_data(client)["user_name"] == "Asha"


@pytest.mark.parametrize(
    "form",
    [
        {**DEMO, "password": "wrong-password"},
        {**DEMO, "password": " demo123 "},
        {**DEMO, "email": "nobody@example.com"},
        {**DEMO, "email": ""},
        {**DEMO, "password": ""},
        {},
    ],
)
def test_failed_login_shows_same_error(client, form):
    response = client.post("/login", data=form)

    assert response.status_code == 200
    assert ERROR in response.data
    assert session_data(client) == {}


def test_failed_login_keeps_email_but_not_password(client):
    response = client.post("/login", data={**DEMO, "password": "not-this-one"})

    assert b'value="demo@spendly.com"' in response.data
    assert b"not-this-one" not in response.data


@pytest.mark.parametrize("path", ["/", "/terms", "/privacy"])
def test_nav_reflects_signed_in_state(client, path):
    signed_out = client.get(path).data
    client.post("/login", data=DEMO)
    signed_in = client.get(path).data

    assert b'href="/login"' in signed_out
    assert b'href="/logout"' not in signed_out
    assert b"Demo User" in signed_in
    assert b'href="/logout"' in signed_in
    assert b'href="/login"' not in signed_in


def test_landing_hides_signup_buttons_when_signed_in(client):
    assert b"Create free account" in client.get("/").data

    client.post("/login", data=DEMO)
    page = client.get("/").data

    assert b"Create free account" not in page
    assert b"See how it works" in page


@pytest.mark.parametrize("method", ["get", "post"])
@pytest.mark.parametrize("path", ["/login", "/register"])
def test_signed_in_user_is_redirected(client, method, path):
    client.post("/login", data=DEMO)

    response = getattr(client, method)(path)

    assert response.status_code == 302
    assert response.location == "/"


def test_logout_clears_the_session(client):
    client.post("/login", data=DEMO)

    response = client.get("/logout")

    assert response.status_code == 302
    assert response.location == "/"
    assert session_data(client) == {}
    assert b'href="/login"' in client.get("/").data


def test_logout_while_signed_out(client):
    response = client.get("/logout")

    assert response.status_code == 302
    assert response.location == "/"


def test_registration_message_still_shows(client):
    response = client.get("/login?registered=1")

    assert b"Account created. Please sign in." in response.data
