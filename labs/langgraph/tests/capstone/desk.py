"""The learner's desk with a finished router: the check of approve_over_api does not depend on the task route_intent."""
import harsh.graph as desk

KINDS = ("status", "rules", "repair")


def route_intent(state):
    intent = state["intent"] if isinstance(state, dict) else state.intent  # an object, when Desk is a dataclass or a Pydantic model
    return intent["kind"] if intent["kind"] in KINDS else "other"


desk.route_intent = route_intent
graph = desk.build_graph()
