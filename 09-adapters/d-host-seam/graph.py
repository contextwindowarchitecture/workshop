"""Where assembly sits in a LangGraph graph: between the read and the model node. The producers read GitHub, the
freeze happens once per run, the assembler decides, and the graph takes the payload in the two places it already takes
text, the SystemMessage and the HumanMessage. A refusal is an edge: the model node never runs, and the host acts on the
trace instead (R-17).

    START -> read -> freeze -> assemble -+-> model -> post -> END      (assembled: the briefing goes to the model node unchanged)
                                         +-> refused -> END            (refused: a comment written from the trace, no model)

    uv run graph.py                                           # the triage run; the model node is scripted (drafts/)
    uv run graph.py --route review-security --version v2 --budget 760   # starved: the refused edge
    CWA_W9D_IMPL=labs uv run graph.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, TypedDict

from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

import briefing
import impl

HERE = Path(__file__).resolve().parent
ROUTES = {"triage": ("issue-7811", "repo-agent-triage/v1", 24_000, "triage-7811"),
          "review-security": ("pr-7820", "repo-agent-review-security/v1", 840, "review-7820")}


class RunState(TypedDict, total=False):
    route: str            # which route the workflow event selected
    version: str          # the route policy version
    budget: int           # budget.input for this attempt
    read: dict[str, Any]  # the GitHub read
    document: dict[str, Any]
    result: Any           # the AssemblyResult
    messages: list[BaseMessage]
    attributes: dict[str, Any]
    outcome: dict[str, Any]
    path: list[str]


def messages_from(handoff: dict[str, Any]) -> list[BaseMessage]:
    """The handoff into the graph: the system entries as the SystemMessage, the one user message as the HumanMessage.
    Nothing is added; the attributes already hash both."""
    return [SystemMessage(content=handoff["agent_definition"]), HumanMessage(content=handoff["prompt"])]


def build(which: str | None = None):
    producers = impl.module("producers", which)
    outcome_module = impl.module("outcome", which)

    def read(state: RunState) -> RunState:
        fixture, _, _, _ = ROUTES[state["route"]]
        return {"read": briefing.read(fixture), "path": state.get("path", []) + ["read"]}

    def freeze(state: RunState) -> RunState:
        route, profile = briefing.registry(state["version"])
        build_snapshot = producers.triage if state["route"] == "triage" else producers.review
        return {"document": build_snapshot(state["read"], route, profile, state["budget"]), "path": state["path"] + ["freeze"]}

    def assemble_node(state: RunState) -> RunState:
        result = briefing.assemble(state["document"])  # the assembler's; this node only carries its result into the state
        h = briefing.handoff(state["document"], result)
        return {"result": result, "attributes": h["attributes"], "messages": messages_from(h) if result.payload is not None else [],
                "path": state["path"] + ["assemble"]}

    def after_assemble(state: RunState) -> str:
        return "refused" if state["result"].payload is None else "model"

    def model(state: RunState) -> RunState:
        _, _, _, draft = ROUTES[state["route"]]
        scripted = json.loads((HERE / "drafts" / f"{draft}.json").read_text(encoding="utf-8"))
        scripted.pop("_comment", None)
        llm = FakeListChatModel(responses=[json.dumps(scripted)])
        return {"messages": state["messages"] + [llm.invoke(state["messages"])], "path": state["path"] + ["model"]}

    def post(state: RunState) -> RunState:
        parsed = json.loads(state["messages"][-1].content)  # the route's contract; a malformed draft fails here, before any screen
        return {"outcome": {"model": "called", "route": state["document"]["route_policy"]["route"], "result": parsed, "comment": parsed.get("comment")},
                "path": state["path"] + ["post"]}

    def refused(state: RunState) -> RunState:
        return {"outcome": outcome_module.host_outcome(state["document"], state["result"].trace), "path": state["path"] + ["refused"]}

    g = StateGraph(RunState)
    for name, fn in (("read", read), ("freeze", freeze), ("assemble", assemble_node), ("model", model), ("post", post), ("refused", refused)):
        g.add_node(name, fn)
    g.add_edge(START, "read")
    g.add_edge("read", "freeze")
    g.add_edge("freeze", "assemble")
    g.add_conditional_edges("assemble", after_assemble, {"model": "model", "refused": "refused"})
    g.add_edge("model", "post")
    g.add_edge("post", END)
    g.add_edge("refused", END)
    return g.compile()


def run(route: str = "triage", version: str | None = None, budget: int | None = None, which: str | None = None) -> RunState:
    _, default_version, default_budget, _ = ROUTES[route]
    graph = build(which)
    return graph.invoke({"route": route, "version": version or default_version, "budget": budget or default_budget, "path": []},
                        config={"metadata": {"cwa.route": route}})


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--route", choices=sorted(ROUTES), default="triage")
    p.add_argument("--version", help="v1 or v2 (review-security only)")
    p.add_argument("--budget", type=int)
    args = p.parse_args(argv)
    version = f"repo-agent-{args.route}/{args.version}" if args.version else None
    try:
        state = run(args.route, version, args.budget)
    except NotImplementedError as todo:
        print(f"not written yet: {todo}")
        return 2
    print("path:", " -> ".join(state["path"]))
    print("run metadata:", json.dumps({k: v for k, v in state["attributes"].items() if k != "cwa.handoff.agent_definition.sha256" and k != "cwa.handoff.prompt.sha256"}))
    if state["messages"]:
        print(f"messages to the model node: {len(state['messages']) - 1} in ({type(state['messages'][0]).__name__}, {type(state['messages'][1]).__name__}), 1 out")
    print("outcome:", json.dumps(state["outcome"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
