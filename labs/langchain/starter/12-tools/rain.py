"""A tool that asks another computer: tomorrow's rain, from a web service. Run with  python rain.py"""
import time

import httpx
from langchain.agents import create_agent
from langchain.tools import tool

import rain_service

SYSTEM = "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Members grow onions, grapes and tomatoes. Answer in at most three short sentences, in simple words. Use your tools for rates, charges and rain; never calculate or guess them yourself."
ADDRESS = rain_service.start()  # the app knows the address; the model never sees it


@tool
def careless_rain(village: str) -> int:
    """How much rain is expected tomorrow in a village near Nashik, in millimetres."""
    return httpx.get(ADDRESS, params={"village": village}).json()["rain_mm"]


@tool
def rain_tomorrow(village: str) -> str:
    """How much rain is expected tomorrow in a village near Nashik, in millimetres."""
    try:
        answer = httpx.get(ADDRESS, params={"village": village}, timeout=2)
        if answer.status_code == 404:
            return f"There is no weather station in {village}. Ask for the nearest larger place."
        answer.raise_for_status()
        return f"{answer.json()['rain_mm']} mm of rain are expected tomorrow in {village}."
    except httpx.TimeoutException:
        return "The weather service did not answer in time. Say that there is no forecast at the moment."
    except httpx.HTTPError:
        return "The weather service has a fault. Say that there is no forecast at the moment."


for rain in [careless_rain, rain_tomorrow]:
    print(f"--- {rain.name}")
    for village in ["Lasalgaon", "Shirwade", "Niphad", "Yeola"]:
        started = time.time()
        try:
            result = rain.invoke({"village": village})
        except Exception as error:
            result = f"STOPPED with {type(error).__name__}: {error}"
        print(f"{village:9} {time.time() - started:.1f} s  {result}")

print("--- Navin with rain_tomorrow")
agent = create_agent("openai:ai-chat", tools=[rain_tomorrow], system_prompt=SYSTEM)
for question in ["How much rain will Lasalgaon get tomorrow? I want to leave my onions in the open.",
                 "How much rain will Shirwade get tomorrow?",
                 "How much rain will Niphad get tomorrow?"]:
    result = agent.invoke({"messages": [{"role": "user", "content": question}]})
    print(f"> {question}\n  {result['messages'][-1].content}")
