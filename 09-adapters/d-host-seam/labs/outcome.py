"""Your mapping from a refusal to a host outcome: host_outcome(document, trace) -> {"model": "called" | "not called",
"route", "comment" (None when the model node runs; otherwise text written from the trace: the reason, the recovery action
in the host's words, what was left out for budget, the budget and policy version), "metadata" (the run's metadata, with
cwa.refused, and on a refusal cwa.refused.reason and cwa.recovery.action)}. The README's Lab 3 says what each field is for."""

from __future__ import annotations

from typing import Any


def host_outcome(document: dict[str, Any], trace: dict[str, Any]) -> dict[str, Any]:
    raise NotImplementedError("labs/outcome.py: host_outcome")
