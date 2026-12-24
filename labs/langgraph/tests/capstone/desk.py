"""The learner's desk with a finished router: the check of approve_over_api does not depend on the task route_intent."""
import harsh.graph as desk

KINDS = ("status", "rules", "repair")
desk.route_intent = lambda state: state["intent"]["kind"] if state["intent"]["kind"] in KINDS else "other"
graph = desk.build_graph()
