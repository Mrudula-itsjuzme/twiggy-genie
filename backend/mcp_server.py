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


def _safe_call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except (ValueError, LookupError, PermissionError) as exc:
        return {"error": str(exc)}
    except Exception:
        return {"error": "Internal tool error"}


@mcp.tool()
def get_restaurants(city: Optional[str] = None, cuisine: Optional[str] = None,
                    open_only: bool = False, min_rating: Optional[float] = None):
    """Discover restaurants, optionally filtered by city, cuisine, open status, or rating."""
    authenticated_user()
    return _safe_call(commerce.list_restaurants, city, cuisine, open_only, min_rating)


@mcp.tool()
def get_menu(restaurant_id: str, diet: Optional[str] = None,
             allergens: Optional[list[str]] = None, jain: bool = False,
             vegetarian: bool = False, max_price: Optional[float] = None,
             spice_level: Optional[int] = None):
    """Get a restaurant menu with deterministic dietary and allergy filtering (profile enforced)."""
    user_id = authenticated_user()
    return _safe_call(
        commerce.get_menu,
        restaurant_id, diet, allergens, jain, vegetarian, max_price, spice_level,
        user_id=user_id,
    )


@mcp.tool()
def search_dishes(query: Optional[str] = None, city: Optional[str] = None,
                  diet: Optional[str] = None, allergens: Optional[list[str]] = None,
                  jain: bool = False, max_price: Optional[float] = None,
                  spice_level: Optional[int] = None, limit: int = 25,
                  open_only: bool = False):
    """Search dishes with diet, allergy, budget, spice, and city constraints (profile enforced)."""
    user_id = authenticated_user()
    return _safe_call(
        commerce.search_dishes,
        city, query, diet, allergens, jain, max_price, spice_level, limit,
        open_only=open_only, user_id=user_id,
    )


@mcp.tool()
def get_cart():
    """Get the authenticated user's live cart and current server-calculated pricing."""
    return _safe_call(commerce.get_cart, authenticated_user())


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1):
    """Add a dish to the authenticated user's cart (enforces open status, single restaurant, diet & allergens)."""
    return _safe_call(commerce.add_to_cart, authenticated_user(), dish_id, quantity)


@mcp.tool()
def update_cart_item(dish_id: str, quantity: int):
    """Update a cart item's quantity."""
    return _safe_call(commerce.update_cart_item, authenticated_user(), dish_id, quantity)


@mcp.tool()
def remove_from_cart(dish_id: str):
    """Remove a dish from the authenticated user's cart."""
    return _safe_call(commerce.remove_from_cart, authenticated_user(), dish_id)


@mcp.tool()
def set_cart_address(address: str, lat: float, lng: float):
    """Set the authenticated user's delivery address."""
    return _safe_call(commerce.set_cart_address, authenticated_user(), address, lat, lng)


@mcp.tool()
def get_delivery_eta(dish_ids: list[str], lat: float, lng: float):
    """Calculate preparation plus travel ETA using restaurant coordinates."""
    authenticated_user()
    return _safe_call(commerce.delivery_eta, dish_ids, lat, lng)


@mcp.tool()
def create_checkout_proposal():
    """Create a server-owned immutable checkout review proposal for the current cart."""
    return _safe_call(commerce.create_checkout_proposal, authenticated_user())


@mcp.tool()
def place_order(confirmed: bool = False, proposal_id: Optional[str] = None,
                confirm_high_value: bool = False):
    """Confirm a pending server-owned checkout proposal after explicit user approval."""
    user_id = authenticated_user()
    if confirmed is not True:
        return {"error": "Explicit user confirmation is required"}
    if not proposal_id:
        return {
            "error": "A pending checkout proposal_id is required. Call create_checkout_proposal first and present the exact total to the user for explicit confirmation."
        }
    return _safe_call(
        commerce.confirm_checkout_proposal,
        user_id,
        proposal_id,
        confirm_high_value=confirm_high_value,
    )


@mcp.tool()
def get_orders():
    """Get the authenticated user's order history."""
    return _safe_call(commerce.list_orders, authenticated_user())


@mcp.tool()
def cancel_order(order_id: str):
    """Cancel an order if it is still in confirmed or preparing status."""
    return _safe_call(commerce.cancel_order, authenticated_user(), order_id)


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
        if scheme.lower() == "bearer" and token.strip():
            conn = get_db()
            try:
                row = conn.execute("SELECT id FROM users WHERE token=?", (token.strip(),)).fetchone()
                if row:
                    user_id = row["id"]
            finally:
                conn.close()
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
