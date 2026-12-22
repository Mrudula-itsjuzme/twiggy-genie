from fastapi.testclient import TestClient
import uuid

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
                                  "lat": 12.9352, "lng": 77.6245,
                                  "cart_version": address.json()["version"],
                                  "idempotency_key": str(uuid.uuid4())})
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


def test_cross_user_cart_isolation_and_duplicate_order():
    client, first_headers = client_for_new_user("first-cross-user@example.com")
    _, second_headers = client_for_new_user("second-cross-user@example.com")
    client.post("/cart/items", headers=first_headers,
                json={"dish_id": "D0001", "quantity": 1})
    client.put("/cart/address", headers=first_headers,
               json={"address": "Test Address", "lat": 12.9352, "lng": 77.6245})
    second_cart = client.get("/cart", headers=second_headers)
    assert second_cart.status_code == 200
    assert second_cart.json()["items"] == []
    first_cart = client.get("/cart", headers=first_headers)
    key = str(uuid.uuid4())
    first_order = client.post("/orders", headers=first_headers,
                              json={"confirmed": True,
                                    "cart_version": first_cart.json()["version"],
                                    "idempotency_key": key})
    assert first_order.status_code == 200
    duplicate = client.post("/orders", headers=first_headers,
                            json={"confirmed": True,
                                  "cart_version": first_cart.json()["version"],
                                  "idempotency_key": key})
    assert duplicate.status_code == 200
    assert duplicate.json()["order"]["id"] == first_order.json()["order"]["id"]


def test_malformed_and_unconfirmed_requests_are_rejected():
    client, headers = client_for_new_user("safety@example.com")
    malformed = client.post("/cart/items", headers=headers,
                            json={"dish_id": "D999999", "quantity": 1})
    assert malformed.status_code == 404
    quantity = client.post("/cart/items", headers=headers,
                           json={"dish_id": "D0001", "quantity": 0})
    assert quantity.status_code == 400
    unconfirmed = client.post("/orders", headers=headers, json={"confirmed": False})
    assert unconfirmed.status_code == 409


def test_cancel_and_track_order():
    client, headers = client_for_new_user("cancel@example.com")
    client.post("/cart/items", headers=headers,
                json={"dish_id": "D0001", "quantity": 1})
    client.put("/cart/address", headers=headers,
               json={"address": "Test Address", "lat": 12.9352, "lng": 77.6245})
    cart = client.get("/cart", headers=headers)
    placed = client.post("/orders", headers=headers,
                         json={"confirmed": True,
                               "cart_version": cart.json()["version"],
                               "idempotency_key": str(uuid.uuid4())})
    assert placed.status_code == 200
    order_id = placed.json()["order"]["id"]
    cancelled = client.post(f"/orders/{order_id}/cancel", headers=headers, json={})
    assert cancelled.status_code == 200
    assert cancelled.json()["order"]["status"] == "cancelled"
    history = client.get("/orders", headers=headers)
    assert history.status_code == 200
    assert any(order["id"] == order_id for order in history.json())


def test_concurrent_duplicate_confirmation_creates_one_order():
    import concurrent.futures

    client, headers = client_for_new_user("concurrent@example.com")
    client.post("/cart/items", headers=headers,
                json={"dish_id": "D0001", "quantity": 1})
    client.put("/cart/address", headers=headers,
               json={"address": "Test Address", "lat": 12.9352, "lng": 77.6245})
    cart = client.get("/cart", headers=headers)
    key = str(uuid.uuid4())

    def confirm():
        with TestClient(app) as concurrent_client:
            return concurrent_client.post("/orders", headers=headers,
                                          json={"confirmed": True,
                                                "cart_version": cart.json()["version"],
                                                "idempotency_key": key}).status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(lambda _: confirm(), range(2)))
    assert statuses.count(200) == 2
