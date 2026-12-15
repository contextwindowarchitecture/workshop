"""A refusal mapped to a host outcome. The assembler refusing is not an error the graph logs and moves past; it is a
decision the host acts on: the model node never runs, the run's metadata carries the reason, and the work item gets a
comment that says what would let a retry succeed (the trace's recovery), in the host's own vocabulary."""

from __future__ import annotations

from typing import Any

RECOVERY = {
    "precompute_summary": "the diff items need precomputed summaries (variants) so fitting can shorten them instead of dropping them",
    "retrieve_narrower": "the producers sent more evidence than fits even as summaries; narrow the diff set or raise the budget",
    "request_context": "no evidence was dropped for budget: the producers or admission left the route without its evidence",
}


def host_outcome(document: dict[str, Any], trace: dict[str, Any]) -> dict[str, Any]:
    """What the workflow does with an assembly: let the graph reach its model node with the briefing, or stop at the
    refused edge with a comment and run metadata. The comment is written from the trace, never from a model."""
    route = document["route_policy"]["route"]
    if not trace["refused"]["bool"]:
        return {"model": "called", "route": route, "comment": None,
                "metadata": {"cwa.refused": False, "cwa.snapshot_digest": trace["context"]["snapshot_digest"], "cwa.input_tokens": trace["result"]["input_tokens"]}}
    reason = trace["refused"]["reason"]
    action = (trace.get("recovery") or {}).get("action")
    dropped = [r["item_id"] for r in trace["excluded"] if r["reason"] == "over_budget"]
    comment = (f"The repository agent did not run its {route.split('/')[-1]} model: the briefing was refused ({reason}). "
               + (f"Recovery: {action}, {RECOVERY.get(action, action)}. " if action else "")
               + (f"Left out for budget: {', '.join(dropped)}. " if dropped else "")
               + f"Budget {document['budget']['input']} input tokens under {document['route_policy']['version']}.")
    return {"model": "not called", "route": route, "comment": comment,
            "metadata": {"cwa.refused": True, "cwa.refused.reason": reason, "cwa.recovery.action": action, "cwa.snapshot_digest": trace["context"]["snapshot_digest"]}}
