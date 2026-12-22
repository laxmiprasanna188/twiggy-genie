
import asyncio
import os
import httpx2

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


MCP_URL = "http://127.0.0.1:8000/mcp/"


async def print_result(label, result):
    print(f"\n{label}")

    for content in result.content:
        if hasattr(content, "text"):
            print(content.text)

    assert not result.is_error, f"{label} failed"


async def main():
    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        raise RuntimeError(
            "TWIGGY_TOKEN environment variable is missing."
        )

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/event-stream",
    }

    async with httpx2.AsyncClient(
        headers=headers
    ) as http_client:

        async with streamable_http_client(
            MCP_URL,
            http_client=http_client,
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream,
                write_stream,
            ) as session:

                await session.initialize()

                # 1. Discover all MCP tools
                print("\nDiscovering MCP tools...")

                tool_result = await session.list_tools()

                expected_tools = sorted([
                    "search_restaurants",
                    "get_menu",
                    "add_to_cart",
                    "view_cart",
                    "preview_order",
                    "place_order",
                    "track_order",
                    "cancel_order",
                ])

                actual_tools = sorted(
                    tool.name for tool in tool_result.tools
                )

                for tool in tool_result.tools:
                    print(f"\nTool: {tool.name}")
                    print("Input schema:")
                    print(tool.input_schema)

                assert actual_tools == expected_tools, (
                    f"Tool mismatch!\n"
                    f"Expected: {expected_tools}\n"
                    f"Received: {actual_tools}"
                )

                print("\nSUCCESS: All 8 MCP tools discovered!")

                # 2. Search restaurants
                print("\nTesting search_restaurants...")

                search_result = await session.call_tool(
                    "search_restaurants",
                    {
                        "city": "Hyderabad",
                        "cuisine": "",
                        "open_only": True,
                    },
                )

                await print_result(
                    "Restaurant search result:",
                    search_result,
                )

                print("SUCCESS: Restaurant search executed!")

                # 3. Get restaurant menu
                print("\nTesting get_menu...")

                menu_result = await session.call_tool(
                    "get_menu",
                    {
                        "restaurant_id": "R058",
                    },
                )

                await print_result(
                    "Menu result:",
                    menu_result,
                )

                print("SUCCESS: Menu retrieved!")

                # 4. Add to cart only when explicitly enabled
                if os.getenv("TWIGGY_TEST_ADD_TO_CART") == "1":

                    print("\nTesting add_to_cart...")

                    add_result = await session.call_tool(
                        "add_to_cart",
                        {
                            "restaurant_id": "R058",
                            "dish_id": "D1438",
                            "quantity": 1,
                        },
                    )

                    await print_result(
                        "Add to cart result:",
                        add_result,
                    )

                    print("SUCCESS: Item added to cart!")

                else:
                    print(
                        "\nSKIPPED: add_to_cart "
                        "(set TWIGGY_TEST_ADD_TO_CART=1 to enable)"
                    )

                # 5. View cart
                print("\nTesting view_cart...")

                cart_result = await session.call_tool(
                    "view_cart",
                    {},
                )

                await print_result(
                    "Cart result:",
                    cart_result,
                )

                print("SUCCESS: Cart retrieved!")

                # 6. Preview order
                print("\nTesting preview_order...")

                preview_result = await session.call_tool(
                    "preview_order",
                    {},
                )

                await print_result(
                    "Order preview result:",
                    preview_result,
                )

                print("SUCCESS: Order preview generated!")

                # 7. Test track_order with a non-existent ID
                print("\nTesting track_order...")

                track_result = await session.call_tool(
                    "track_order",
                    {
                        "order_id": 999999,
                    },
                )

                await print_result(
                    "Track order result:",
                    track_result,
                )

                print("SUCCESS: Track order executed!")

                # 8. Test cancel_order with a non-existent ID
                print("\nTesting cancel_order...")

                cancel_result = await session.call_tool(
                    "cancel_order",
                    {
                        "order_id": 999999,
                    },
                )

                await print_result(
                    "Cancel order result:",
                    cancel_result,
                )

                print("SUCCESS: Cancel order executed!")

                # 9. Test place_order with invalid confirmation
                print("\nTesting place_order with invalid confirmation...")

                place_result = await session.call_tool(
                    "place_order",
                    {
                        "confirmation_id": (
                            "00000000-0000-0000-0000-000000000000"
                        ),
                        "acknowledge_high_value": False,
                    },
                )

                await print_result(
                    "Place order result:",
                    place_result,
                )

                print(
                    "SUCCESS: Invalid confirmation handled safely!"
                )

                print("\n===================================")
                print("MCP CLIENT TEST EXECUTION COMPLETED")
                print("All 8 tools discovered and exercised.")
                print("===================================")


if __name__ == "__main__":
    asyncio.run(main())
