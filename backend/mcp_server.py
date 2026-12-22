from contextvars import ContextVar
from typing import Optional

from mcp.server.fastmcp import FastMCP

from . import commerce
from .db import get_db


current_user_id: ContextVar[Optional[int]] = ContextVar("mcp_user_id", default=None)
mcp = FastMCP("Twiggy Genie MCP", json_response=True, stateless_http=True)


def authenticated_user():
    user_id = current_user_id.get()
    if user_id is None:
        raise PermissionError("Missing or invalid bearer token")
    return user_id


@mcp.tool()
def get_restaurants(city: Optional[str] = None, cuisine: Optional[str] = None,
                    open_only: bool = False, min_rating: Optional[float] = None):
    """Discover restaurants, optionally filtered by city, cuisine, open status, or rating."""
    return commerce.list_restaurants(city, cuisine, open_only, min_rating)


@mcp.tool()
def get_menu(restaurant_id: str, diet: Optional[str] = None,
             allergens: Optional[list[str]] = None, jain: bool = False,
             vegetarian: bool = False, max_price: Optional[float] = None,
             spice_level: Optional[int] = None):
    """Get a restaurant menu with deterministic dietary and allergy filtering."""
    return commerce.get_menu(restaurant_id, diet, allergens, jain, vegetarian,
                             max_price, spice_level)


@mcp.tool()
def search_dishes(query: Optional[str] = None, city: Optional[str] = None,
                  diet: Optional[str] = None, allergens: Optional[list[str]] = None,
                  jain: bool = False, max_price: Optional[float] = None,
                  spice_level: Optional[int] = None, limit: int = 25):
    """Search dishes with diet, allergy, budget, spice, and city constraints."""
    return commerce.search_dishes(city, query, diet, allergens, jain,
                                  max_price, spice_level, limit)


@mcp.tool()
def get_cart():
    """Get the authenticated user's live cart and current server-calculated pricing."""
    return commerce.get_cart(authenticated_user())


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1):
    """Add a dish to the authenticated user's cart."""
    return commerce.add_to_cart(authenticated_user(), dish_id, quantity)


@mcp.tool()
def update_cart_item(dish_id: str, quantity: int):
    """Update a cart item's quantity."""
    return commerce.update_cart_item(authenticated_user(), dish_id, quantity)


@mcp.tool()
def remove_from_cart(dish_id: str):
    """Remove a dish from the authenticated user's cart."""
    return commerce.remove_from_cart(authenticated_user(), dish_id)


@mcp.tool()
def set_cart_address(address: str, lat: float, lng: float):
    """Set the authenticated user's delivery address."""
    return commerce.set_cart_address(authenticated_user(), address, lat, lng)


@mcp.tool()
def get_delivery_eta(dish_ids: list[str], lat: float, lng: float):
    """Calculate preparation plus travel ETA using restaurant coordinates."""
    return commerce.delivery_eta(dish_ids, lat, lng)


@mcp.tool()
def place_order(confirmed: bool, cart_version: Optional[int] = None,
                idempotency_key: Optional[str] = None):
    """Place an order only when confirmed is true; closed restaurants are rejected."""
    if confirmed is not True:
        return {"error": "Explicit confirmation is required"}
    if not idempotency_key:
        return {"error": "An idempotency key is required"}
    return commerce.place_order(authenticated_user(), True,
                                cart_version=cart_version,
                                idempotency_key=idempotency_key)


@mcp.tool()
def get_orders():
    """Get the authenticated user's order history."""
    return commerce.list_orders(authenticated_user())


@mcp.tool()
def cancel_order(order_id: str):
    """Cancel an order if it is still in confirmed or preparing status."""
    return commerce.cancel_order(authenticated_user(), order_id)


class BearerAuthMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
        authorization = headers.get("authorization", "")
        scheme, _, token = authorization.partition(" ")
        user_id = None
        if scheme.lower() == "bearer" and token:
            conn = get_db()
            row = conn.execute("SELECT id FROM users WHERE token=?", (token.strip(),)).fetchone()
            conn.close()
            if row:
                user_id = row["id"]
        if user_id is None:
            await send({
                "type": "http.response.start",
                "status": 401,
                "headers": [(b"content-type", b"application/json")],
            })
            await send({
                "type": "http.response.body",
                "body": b'{"error":"Missing or invalid bearer token"}',
            })
            return
        token_reset = current_user_id.set(user_id)
        try:
            await self.app(scope, receive, send)
        finally:
            current_user_id.reset(token_reset)


mcp_app = BearerAuthMiddleware(mcp.streamable_http_app())
