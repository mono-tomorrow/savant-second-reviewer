# Savant Second Reviewer

An agent workflow that sends an entire smart-contract codebase to **SubQ Savant 1.4** in one 4M-context request for an independent second-pass security review, then cross-checks its findings against a duplicate registry before anything is reported.

Built for the SubQ Contextmaxxing Competition — Best Agent Workflow.

## Why a second reviewer, and why long context

I hunt smart-contract bugs in authorized bug-bounty programs. My first pass is a multi-agent scout that reads a protocol's code in chunks — and chunking is exactly where cross-contract bugs hide: an invariant assumed in one contract and broken in another never appears in the same chunk.

So Savant is wired in as the second reviewer. One request carries the whole repository — contracts and interfaces together — inside its 4M-token context, and Savant returns an independent review (architecture map, cross-contract trust assumptions, grounded concerns, follow-up test ideas) that I diff against the first pass and a duplicate registry of everything already scouted or publicly reported. The long context is the core of the workflow, not a convenience: the review only works if the model can hold the whole system at once.

## How it uses Savant

- `savant_review.py` — walks a repo, concatenates its Solidity sources (skipping tests/mocks), and sends them as **one** Chat Completions request to `subq-savant-1.4` at `api.subq.ai/v1`. API key from the `SUBQ_API_KEY` environment variable.
- `savant_answer.py` — the same integration as a stdin→stdout answer provider inside a Q&A agent workflow. This is how I learned Savant's operating characteristics in daily use.
- `docs/demo-run.md` — a real demo run: the public, heavily audited OpenZeppelin Contracts library reviewed whole, in a single request, with input size, latency, and token usage recorded.

## Operating notes (learned the hard way)

- **Savant reasons before it answers.** If `max_tokens` is too small, the whole budget is spent thinking and the answer comes back empty. We run 8192+ for Q&A and 16384 for repo reviews — and even then, very large inputs can consume the full budget in reasoning (see the demo log for an honest example: a 244k-token prompt was accepted and reasoned over, but produced no final answer at an 8192 cap).
- **It is a reviewer, never a source of truth.** In a target-discovery test Savant invented URLs and names. Every nomination or finding it produces is verified live and checked against a duplicate registry before it is trusted.
- **Throughput is low** on huge prompts (minutes, not seconds) — fine for a second pass, wrong for interactive use.

## Verified so far

- API smoke test passed (10 Dec 2026).
- On a planted-reentrancy test contract, Savant reported the bug as Critical and invented no extra findings.
- The answer wrapper passed a real-question end-to-end test in the Q&A workflow.
- Whole-repo demo review of OpenZeppelin Contracts in a single request (see `docs/demo-run.md`).

## Usage

```bash
export SUBQ_API_KEY=...        # from subq.ai — never commit this
python3 savant_review.py /path/to/repo
echo "your question" | python3 savant_answer.py
```

Python 3 standard library only; no dependencies.

## Limitations

- Findings are leads, not disclosures: each one needs human verification, a duplicate check, and a proof of concept before it means anything.
- Reasoning-token consumption grows with input size; extremely large repos may need a higher `max_tokens` or a trimmed source set.
- Only Solidity sources are collected by default (`.sol`); other languages need a one-line change in `collect()`.
