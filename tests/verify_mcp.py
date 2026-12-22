import asyncio
import httpx

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main():
    login = httpx.post(
        "http://127.0.0.1:8000/auth/login",
        json={"email": "demo@twiggy.local", "password": "demo123"},
    )
    login.raise_for_status()
    token = login.json()["access_token"]
    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}) as http:
        transport = streamable_http_client(
            "http://127.0.0.1:8001/mcp",
            http_client=http,
        )
        async with transport as (read, write, _):
            async with ClientSession(read, write) as session:
                initialized = await session.initialize()
                tools = await session.list_tools()
                invoked = await session.call_tool(
                    "get_restaurants",
                    {"city": "Bengaluru", "open_only": True},
                )
                print({
                    "server": initialized.serverInfo.name,
                    "tools": [tool.name for tool in tools.tools],
                    "invocation_is_error": invoked.isError,
                    "invocation_content": [item.text for item in invoked.content if hasattr(item, "text")][:1],
                })


if __name__ == "__main__":
    asyncio.run(main())
