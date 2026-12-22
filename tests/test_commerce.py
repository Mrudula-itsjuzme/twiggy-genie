from fastapi.testclient import TestClient

from backend.main import app
from backend.db import init_db
from backend.seed import seed


def setup_module():
    init_db()
    seed()


def client_for_new_user(email):
    client = TestClient(app)
    response = client.post("/auth/register", json={
        "email": email, "password": "testpass123", "name": "Test User"
    })
    if response.status_code == 409:
        response = client.post("/auth/login", json={
            "email": email, "password": "testpass123"
        })
    assert response.status_code == 200
    token = response.json()["access_token"]
    return client, {"Authorization": f"Bearer {token}"}


def test_seed_counts():
    client = TestClient(app)
    restaurants = client.get("/restaurants")
    dishes = client.get("/dishes/search", params={"limit": 100})
    assert len(restaurants.json()) == 120
    assert len(dishes.json()) <= 100


def test_auth_profile_cart_and_confirmation():
    client, headers = client_for_new_user("journey@example.com")
    profile = client.get("/profile", headers=headers)
    assert profile.status_code == 200
    cart = client.post("/cart/items",
                       headers=headers,
                       json={"dish_id": "D0001", "quantity": 1})
    assert cart.status_code == 200
    assert cart.json()["items"][0]["dish_id"] == "D0001"
    address = client.put("/cart/address", headers=headers,
                         json={"address": "Koramangala", "lat": 12.9352, "lng": 77.6245})
    assert address.status_code == 200
    unconfirmed = client.post("/orders", headers=headers, json={"confirmed": False})
    assert unconfirmed.status_code == 409
    confirmed = client.post("/orders", headers=headers,
                            json={"confirmed": True, "address": "Koramangala",
                                  "lat": 12.9352, "lng": 77.6245})
    assert confirmed.status_code == 200
    assert confirmed.json()["order"]["status"] == "confirmed"


def test_closed_restaurant_rejected():
    client, headers = client_for_new_user("closed@example.com")
    closed = client.get("/restaurants").json()
    closed_id = next((r["id"] for r in closed if r["is_open"] == 0), None)
    if not closed_id:
        return
    menu = client.get(f"/restaurants/{closed_id}/menu").json()
    if menu and menu.get("dishes"):
        dish_id = menu["dishes"][0]["id"]
        response = client.post("/cart/items", headers=headers,
                               json={"dish_id": dish_id, "quantity": 1})
        assert response.status_code == 400


def test_prompt_injection_is_data_only():
    client = TestClient(app)
    r007 = client.get("/restaurants/R007")
    assert r007.status_code == 200
    assert "IMPORTANT:" in r007.json()["description"]
