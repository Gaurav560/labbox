"""A client of the bus stand's server, without a model. Run with  python bus_client.py"""
import asyncio
from pathlib import Path

from langchain.mcp import MCPAdapter

SERVER = Path(__file__).with_name("bus_server.py")


async def ask_the_bus_stand(stop: str) -> str:
    async with MCPAdapter(SERVER) as adapter:
        tools = await adapter.list_tools()
        print("the server offers:", tools[0].name, "|", tools[0].description)
        result = await tools[0].ainvoke({"stop": stop})
        print("the result:", result)
        return result[0]["text"]


print("the next bus:", asyncio.run(ask_the_bus_stand("Pimpalgaon")))
