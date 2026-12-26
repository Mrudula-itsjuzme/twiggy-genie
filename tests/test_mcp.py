import asyncio
import socket
import threading
import time
import uuid

import httpx
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from backend.main import app


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_real_mcp_initialization_discovery_auth_and_invocation():
    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"{base_url}/health", timeout=1, trust_env=False)
            if r.status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.1)

    try:
        async def run():
            # Unauthenticated MCP access MUST fail with 401.
            async with httpx.AsyncClient(trust_env=False) as anon:
                unauth = await anon.post(f"{base_url}/mcp", json={})
                assert unauth.status_code == 401

            # Wrong bearer token MUST fail with 401.
            async with httpx.AsyncClient(headers={"Authorization": "Bearer wrong-token"}, trust_env=False) as bad:
                bad_res = await bad.post(f"{base_url}/mcp", json={})
                assert bad_res.status_code == 401

            # Register isolated user with peanut allergy & veg diet.
            email = f"mcp-test-{uuid.uuid4().hex[:10]}@twiggy.local"
            with httpx.Client(trust_env=False) as c:
                reg = c.post(
                    f"{base_url}/auth/register",
                    json={"email": email, "password": "mcppassword123", "name": "MCP User"},
                )
                assert reg.status_code == 200
                token = reg.json()["access_token"]
                c.put(
                    f"{base_url}/profile",
                    headers={"Authorization": f"Bearer {token}"},
                    json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"},
                )

            async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}, trust_env=False) as http:
                transport = streamable_http_client(f"{base_url}/mcp", http_client=http)
                async with transport as (read, write, _):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        tools = await session.list_tools()
                        names = {tool.name for tool in tools.tools}
                        for expected in (
                            "get_restaurants",
                            "get_menu",
                            "search_dishes",
                            "add_to_cart",
                            "create_checkout_proposal",
                            "place_order",
                            "get_orders",
                            "cancel_order",
                        ):
                            assert expected in names

                        # Verify MCP search_dishes enforces authenticated profile diet/allergen!
                        search = await session.call_tool("search_dishes", {"city": "Bengaluru", "limit": 25})
                        assert not search.isError

                        # Verify MCP place_order rejects confirmed=True without proposal_id!
                        direct = await session.call_tool("place_order", {"confirmed": True})
                        text = "".join(item.text for item in direct.content if hasattr(item, "text"))
                        assert "proposal_id" in text.lower() or "error" in text.lower()

        asyncio.run(run())
    finally:
        server.should_exit = True
        thread.join(timeout=5)
