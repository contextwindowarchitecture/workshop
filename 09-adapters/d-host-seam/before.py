"""What the triage agent gets today: a LangGraph agent with one tool. Its messages are the pinned agent definition, the
constant prompt, its own tool call, and the one ToolMessage it then reads for itself, in which a maintainer, a drive-by
commenter, the agent's own earlier comment and an instruction hidden in the issue body all arrive together, with nothing
marking whose words may direct it.

    uv run before.py
"""

from __future__ import annotations

import briefing


def tool_result(r: dict) -> str:
    """`gh issue view 7811 --comments`, as the tool returns it: one string."""
    iss = r["issue"]
    lines = [f"title:\t{iss['title']}", f"state:\t{iss['state']}", f"author:\t{iss['author']}", f"labels:\t{', '.join(iss['labels'])}", "--", iss["body"]]
    for c in r["comments"]:
        lines += ["--", f"{c['author']} • {c['created_at']}", c["body"]]
    return "\n".join(lines)


def page(r: dict) -> str:
    iss = r["issue"]
    lines = [f"# {r['agent']['name']}: what the agent gets today", "",
             "The graph is create_react_agent(model, tools=[gh_issue_view]). Its messages when the model answers:", "",
             f"SystemMessage   {r['agent']['source']} at {r['agent']['sha']}, pinned in .github/repo-agent.yml",
             "HumanMessage    Run the agent task",
             f"AIMessage       tool_calls: [gh_issue_view(number={iss['number']}, comments=True)]",
             "ToolMessage     one string, below", "", tool_result(r), "",
             "No source today for: the duplicate candidates, the earlier run's conclusion, the requester's permission."]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(page(briefing.read()), end="")
