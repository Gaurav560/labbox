"""Does a booking wait for the manager? Run with  python one_booking.py"""
from agent import booking_agent
from booking import BOOKINGS

question = {"messages": [{"role": "user", "content": "Please book 80 crates of onions for 10 days."}]}
result = booking_agent().invoke(question, {"configurable": {"thread_id": "M-104"}})
if result.get("__interrupt__"):
    request = result["__interrupt__"][0].value["action_requests"][0]
    print("The run waits. The manager reads:", request["name"], request["args"])
else:
    print("The run did not wait. Navin says:", result["messages"][-1].content)
print("bookings made:", BOOKINGS)
