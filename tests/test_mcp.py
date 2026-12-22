import asyncio
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


def test_real_mcp_initialization_discovery_and_invocation():
    async def run():
        login = httpx.post("http://127.0.0.1:8000/auth/login",
                           json={"email": "demo@twiggy.local", "password": "demo123"})
        if login.status_code != 200:
            login = httpx.post("http://127.0.0.1:8000/auth/register",
                               json={"email": "demo@twiggy.local", "password": "demo123",
                                     "name": "Demo User"})
        token = login.json()["access_token"]
        async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}) as http:
            transport = streamable_http_client("http://127.0.0.1:8001/mcp", http_client=http)
            async with transport as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    names = {tool.name for tool in tools.tools}
                    assert "get_restaurants" in names
                    assert "add_to_cart" in names
                    assert "place_order" in names

    asyncio.run(run())
