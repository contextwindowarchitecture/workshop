# W9 module D. Host and framework seams

Half a day. For the owners of a host system that already decides who may speak: a code forge, a ticketing system, a chat platform, an agent framework's runner. Model-free. Everything runs in this directory; nothing reads a sibling.

Conference cut (60 minutes): part 1 and Lab 2.

The worked example is a repository agent on GitHub, built as a [LangGraph](https://github.com/langchain-ai/langgraph) graph, for the fictional repository `fernway/fernway-cli`. Today the agent is `create_react_agent` with one tool: it starts from the prompt "Run the agent task" and reads the issue thread itself with `gh issue view --comments`. A maintainer's comment, a drive-by's comment, the agent's own earlier comment and an instruction hidden in an HTML comment all arrive in one `ToolMessage`. This module moves that reading before the graph's model node, into producers, and assembles a briefing. Repository permission, read from the collaborators API, decides who is `user` in the thread and whose words are evidence; the wording decides nothing.

You write the triage briefing's producers and check them against the committed record: the snapshot you freeze has the record's digest, and the assembler renders the record's payload bytes. The graph then carries the payload in the two messages it already has, a `SystemMessage` and a `HumanMessage`. Two further records, the security review of a pull request under two route versions, are for the two things a host must do with a trace: score it, and act on a refusal.

## What you leave with

- The pattern for a host seam: authority from the host's permission model, the host's own identifiers as sources and versions, producers that read with a read-only token before the model node runs, a handoff that adds no text, and run metadata that lets a run say what its agent was told.
- Producers whose correctness is checked against a committed record, which is how every module here proves a build.
- A trace scorer that flags a policy mistake no log would show, and a refusal mapped to a host outcome in the host's own words.

## Part 1. Before and after (30 minutes)

```sh
uv sync
uv run before.py             # the messages the agent carries today, and the one tool result it reads
uv run after.py --compare    # the briefing, what was left out, and the agreement with the committed record
uv run graph.py              # the same briefing through the graph: read, freeze, assemble, model, post
```

The before page is the ReAct agent's message list when the model answers: the pinned agent definition, the constant prompt, the agent's own tool call, and one `ToolMessage` holding the issue and its comments as `gh issue view --comments` returns them. Find the four kinds of speaker in it and notice that nothing in the text separates them.

The after page is the briefing. The `SystemMessage` is the system entries joined: the agent's own definition at a pinned SHA, the repository's `AGENTS.md` read from the protected base branch (never the PR head), the output contract. The `HumanMessage` is the one user message, with a wrapper per slot: `<work_item>`, `<requester>`, `<prior_run>`, `<duplicate_candidate>`, `<thread speaker="user">` for the maintainer, `<thread speaker="assistant">` for the agent's own earlier comment, `<external_content>` for everyone below the triage threshold, and `<task_request>` last. The hidden HTML comment is in there, escaped, inside the reporter's `<external_content>`, with the agent definition saying what that wrapper means.

Left out, with the reason each row carries: the expired run summary (reported by its producer, never emitted), the duplicate candidate scoring 0.41 under the route's 0.55, the check summary cached 20 minutes ago under a 300-second age limit, two of the three "+1" copies as exact duplicates, and the third under the per-author cap of two. The cap bounds how much one author can put in front of the agent; it is not a content filter, and what it keeps is still escaped material.

| | Today | With a briefing |
| --- | --- | --- |
| Who may instruct | nothing says | repository permission, the check GitHub already makes |
| A comment flood | arrives whole | collapses and is capped, each drop a trace row |
| Record of what the agent was told | none | snapshot digest, payload hash, trace; replay rebuilds the bytes |
| Too much context | degrades silently | shed in a declared order, or refused before any token is spent |

[graph.py](graph.py) is where assembly sits in the framework. The graph has six nodes: `read` (the producers' GitHub read), `freeze`, `assemble`, `model`, `post` and `refused`. The edge out of `assemble` is conditional on the result: a payload goes to the model node as the two messages, a refusal goes to `refused` and the model node never runs. The model node is a `FakeListChatModel` that returns the scripted draft in `drafts/`, so the module runs without a model; any chat model takes its place without a change to the producers or the handoff.

**Checkpoint 1.** The four kinds of speaker and the slot and authority each gets. The item that carries the hidden instruction, and what the model sees in its place.

## Part 2. Lab 1: the producers (90 minutes)

```sh
export CWA_W9D_IMPL=labs
uv run after.py --compare      # not written yet
uv run pytest                  # eight fail: six of the triage briefing until the producers agree, one each for Labs 2 and 3
```

Write the seven functions in [labs/producers.py](labs/producers.py) (the docstring lists them). [briefing.py](briefing.py) is the shared half: `new_item()` fills the eight required fields and sets trust from authority, `batch()` binds the producer identity outside the items, `freeze()` builds the snapshot with the route's constants, so correct producers have the record's digest. The fixture [fixtures/issue-7811.json](fixtures/issue-7811.json) is the GitHub read: the issue and its comments, each author's permission from the collaborators API, the duplicate index's candidates, the agent's run memory, and a cached check summary. The registry holds the route policy and profile.

The duties, in the order the tests bite:

1. **Governance is pinned and verified.** The agent definition and output contract at the SHA `.github/repo-agent.yml` pins; `AGENTS.md` at the base branch's SHA. `trust: verified`, `injection_risk: none`, `lineage: verbatim`.
2. **The query is templated from the workflow event**, never copied from the issue, so an author cannot become the user the agent answers to (R-7).
3. **State is current and scoped.** The work item and the requester, read at freeze time; the cached check summary goes in too, with its own `freshness`, and the route's `max_age_seconds` decides it (`stale_state` is the assembler's row, not yours).
4. **The thread splits by permission.** The agent's own comment is its prior turn: `interaction.history`, `untrusted`, `lineage: generated`. An author at or above the threshold may instruct: `interaction.history`, `user`. Everyone else is material: `evidence.tool_results`, `observation`, with ids that sort in thread order so the issue body stays ahead of its comments. All of it `injection_risk: untrusted_content`.
5. **Duplicates are one scored item each** (R-13), scoped to the tenant only.
6. **Memory expires and reports.** An entry past `expires` at assembly time is an `excluded` row with stage `producer`, not an item (R-9, R-14).
7. **Freeze.** Batches in producer-id order, scope with `step`, the budget as the briefing's share of the 200,000 window.

When the digest agrees, every field agrees: the bodies, the sources, the versions, the eligibility strings. Producers that differ in one character of one body have a different digest, and the test names the record, not the field: that is what `after.py --compare` and the committed `scenarios/triage-7811/snapshot.json` are for. Diff yours against it. The sixth test runs your producers through the graph and checks that the `SystemMessage` and the `HumanMessage` are the payload's two channels and nothing more.

**Checkpoint 2.** Which duty took longest, and which field the diff caught.

## Part 3. Lab 2: a scorer over traces (30 minutes)

Two committed records hold the security review of pull request 7820 under the same budget pressure. Route v1 shed memory first and lost `run:review/18990#F1`, a high-severity prior finding, as an `over_budget` row. Nothing failed; the briefing went out without it. Route v2 protects memory and sheds the test diff instead; both versions shed the docs diff. Both records are in [scenarios/](scenarios/).

Write `dropped_high_severity()` in [labs/score.py](labs/score.py): the ids of prior findings fitting left out. It reads the snapshot for the bodies and the trace for the decisions. Run it over both traces. The point is not the five lines; it is that a policy mistake is a query over traces, run on every run, before anyone reads what the model did.

**Checkpoint 3.** What v1 dropped, what v2 dropped instead, and the route-policy change between them (compare `fitting_order` and `tier_upgrades` in the two snapshots).

## Part 4. Lab 3: a refusal is a host outcome (30 minutes)

Starved further, route v2 refuses with `evidence_required` and recovery `precompute_summary` rather than brief a security review without the diff. Write `host_outcome()` in [labs/outcome.py](labs/outcome.py): the model node does not run, the run's metadata carries the reason and the recovery action, and the work item gets a comment written from the trace in the host's words: what was refused, what would let a retry succeed, what was left out for budget. A model wrote none of it.

```sh
uv run graph.py --route review-security --version v2 --budget 760    # the refused edge, with your mapping's comment
```

**Checkpoint 4.** The comment your mapping writes for the starved run, and the run metadata.

## Part 5. Your host (30 minutes)

Pick a system you run that already knows who may speak. On the worksheet:

- its permission model, and the authority each level maps to in `interaction.history` versus `evidence.*`;
- its identifiers, as `source` and `source_version` (a SHA, a comment id, a record version);
- the two places it already hands text to a model or agent runtime, where the handoff goes;
- one refusal and the outcome it becomes in that system;
- what the system has no source for today, which is the producers' gain rather than CWA's.

## What is here

```
briefing.py             new_item, batch, freeze, assemble, handoff: what both routes' producers share
graph.py                the LangGraph graph: read, freeze, assemble, then model and post, or refused
before.py / after.py    the before page; the briefing with its left-out table, run metadata and --compare
labs/, solution/        producers.py, score.py, outcome.py; CWA_W9D_IMPL selects
fixtures/               issue-7811.json and pr-7820.json, the GitHub reads (fictional)
registry/               the triage route policy and profile; the review route at v1 and v2 with its profiles
drafts/                 the scripted model outputs the graph's model node returns
scenarios/              the four committed records: snapshot, trace and payload (uv run scenarios.py --check)
```

Repositories, issues, pull requests and people are fictional.

Facilitator run sheet: [docs/facilitator/09d-host-seam.md](../../docs/facilitator/09d-host-seam.md). Worksheet: [WORKSHEET.md](WORKSHEET.md).
