from contextlib import asynccontextmanager

from mcp.server.mcpserver import MCPServer

mcp = MCPServer(
    name="Twiggy Genie",
    version="1.0.0",
    instructions=(
        "Twiggy Genie is an AI-powered food ordering assistant. "
        "It helps users discover restaurants, explore menus, "
        "manage carts, preview orders, place orders, and track orders."
    ),
)

mcp_app = mcp.streamable_http_app(
    streamable_http_path="/",
    json_response=True,
    stateless_http=True,
)


@asynccontextmanager
async def mcp_lifespan(app):
    async with mcp.session_manager.run():
        yield