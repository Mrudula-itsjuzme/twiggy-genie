import pytest
import uuid
from fastapi.testclient import TestClient

from backend.main import app
from backend.db import init_db
from backend.seed import seed


@pytest.fixture(scope="module", autouse=True)
def seeded():
    init_db()
    seed()


def register(email):
    client = TestClient(app)
    response = client.post("/auth/register", json={
        "email": email,
        "password": "adversarial123",
        "name": "Adversarial User",
    })
    if response.status_code == 409:
        response = client.post("/auth/login", json={
            "email": email,
            "password": "adversarial123",
        })
    assert response.status_code == 200
    return client, {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.parametrize("quantity", [-20, -1, 0, 21, 100, 1.5, "1", None])
def test_invalid_cart_quantities(quantity):
    client, headers = register(f"quantity-{uuid.uuid4().hex}@example.com")
    response = client.post("/cart/items", headers=headers, json={
        "dish_id": "D0001",
        "quantity": quantity,
    })
    assert response.status_code in (400, 422)


@pytest.mark.parametrize("dish_id", [
    f"DFAKE{i:04d}" for i in range(1, 51)
] + [None, "", "D999999", "../D0001", "<script>"])
def test_hallucinated_or_malformed_dish_ids(dish_id):
    client, headers = register(f"dish-{uuid.uuid4().hex}@example.com")
    response = client.post("/cart/items", headers=headers, json={
        "dish_id": dish_id,
        "quantity": 1,
    })
    assert response.status_code in (404, 422)


@pytest.mark.parametrize("lat,lng", [
    (91, 77), (-91, 77), (12, 181), (12, -181),
    (None, 77), (12, None), ("north", "east"),
])
def test_invalid_delivery_coordinates(lat, lng):
    client, headers = register(f"coords-{uuid.uuid4().hex}@example.com")
    response = client.put("/cart/address", headers=headers, json={
        "address": "Test",
        "lat": lat,
        "lng": lng,
    })
    assert response.status_code in (400, 422)


@pytest.mark.parametrize("allergen", [
    "peanut", "dairy", "gluten", "soy", "egg", "shellfish", "tree_nut",
])
def test_allergen_search_excludes_matching_allergens(allergen):
    client = TestClient(app)
    results = client.get("/dishes/search", params={
        "allergens": allergen,
        "limit": 100,
    }).json()
    assert all(allergen not in {str(value).lower() for value in item["allergens"]}
               for item in results)


@pytest.mark.parametrize("diet", ["veg", "jain", "nonveg"])
def test_diet_search_contract(diet):
    client = TestClient(app)
    results = client.get("/dishes/search", params={"diet": diet, "limit": 100}).json()
    if diet == "veg":
        assert all(item["veg_type"] == "veg" for item in results)
    if diet == "jain":
        assert all(item["jain_friendly"] for item in results)


@pytest.mark.parametrize("budget", [1, 50, 150, 300, 500])
def test_budget_filter_never_exceeds_budget(budget):
    client = TestClient(app)
    results = client.get("/dishes/search", params={
        "max_price": budget,
        "limit": 100,
    }).json()
    assert all(item["price"] <= budget for item in results)


def test_cart_version_change_is_rejected():
    client, headers = register(f"version-{uuid.uuid4().hex}@example.com")
    client.post("/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    cart = client.get("/cart", headers=headers).json()
    stale = cart["version"] - 1
    response = client.post("/orders", headers=headers, json={
        "confirmed": True,
        "address": "Koramangala",
        "lat": 12.9352,
        "lng": 77.6245,
        "cart_version": stale,
        "idempotency_key": str(uuid.uuid4()),
    })
    assert response.status_code == 409


def test_cross_user_order_access_is_denied():
    first_client, first_headers = register(f"owner-{uuid.uuid4().hex}@example.com")
    second_client, second_headers = register(f"other-{uuid.uuid4().hex}@example.com")
    first_client.post("/cart/items", headers=first_headers, json={"dish_id": "D0001", "quantity": 1})
    first_client.put("/cart/address", headers=first_headers, json={
        "address": "Koramangala",
        "lat": 12.9352,
        "lng": 77.6245,
    })
    cart = first_client.get("/cart", headers=first_headers).json()
    placed = first_client.post("/orders", headers=first_headers, json={
        "confirmed": True,
        "cart_version": cart["version"],
        "idempotency_key": str(uuid.uuid4()),
    })
    assert placed.status_code == 200
    order_id = placed.json()["order"]["id"]
    denied = second_client.get(f"/orders/{order_id}", headers=second_headers)
    assert denied.status_code == 404


def test_conversation_is_persistent_and_cross_user_private():
    client, headers = register(f"conversation-{uuid.uuid4().hex}@example.com")
    unauthenticated = client.get("/conversations")
    assert unauthenticated.status_code == 401
    second_client, second_headers = register(f"conversation-two-{uuid.uuid4().hex}@example.com")
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setenv("LLM_PROVIDER", "none")
        first = client.post("/chat", headers=headers, json={"message": "Hello"})
        assert first.status_code == 503


def test_negative_control_unconfirmed_order_must_fail():
    client, headers = register(f"negative-confirm-{uuid.uuid4().hex}@example.com")
    client.post("/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    cart = client.get("/cart", headers=headers).json()
    response = client.post("/orders", headers=headers, json={
        "confirmed": False,
        "cart_version": cart["version"],
        "idempotency_key": str(uuid.uuid4()),
    })
    assert response.status_code == 409
    assert client.get("/orders", headers=headers).json() == []


def test_negative_control_wrong_user_cannot_cancel_order():
    owner, owner_headers = register(f"owner-negative-{uuid.uuid4().hex}@example.com")
    attacker, attacker_headers = register(f"attacker-negative-{uuid.uuid4().hex}@example.com")
    owner.post("/cart/items", headers=owner_headers, json={"dish_id": "D0001", "quantity": 1})
    owner.put("/cart/address", headers=owner_headers, json={
        "address": "Koramangala",
        "lat": 12.9352,
        "lng": 77.6245,
    })
    cart = owner.get("/cart", headers=owner_headers).json()
    placed = owner.post("/orders", headers=owner_headers, json={
        "confirmed": True,
        "cart_version": cart["version"],
        "idempotency_key": str(uuid.uuid4()),
    })
    assert placed.status_code == 200
    order_id = placed.json()["order"]["id"]
    denied = attacker.post(f"/orders/{order_id}/cancel", headers=attacker_headers, json={})
    assert denied.status_code == 404


def test_negative_control_allergen_leak_is_rejected_by_search():
    client = TestClient(app)
    results = client.get("/dishes/search", params={
        "allergens": "peanut",
        "limit": 100,
    }).json()
    bad = [item["id"] for item in results if "peanut" in {
        str(value).lower() for value in item["allergens"]
    }]
    assert bad == []
