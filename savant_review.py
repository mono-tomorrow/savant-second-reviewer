#!/usr/bin/env python3
"""Savant Second Reviewer: whole-repo security review in ONE long-context request.

Walks a repository, concatenates its Solidity sources, and sends them to
SubQ Savant 1.4 (4M-token context) as a single Chat Completions request.
The model acts as an independent second reviewer: it sees cross-contract
context that chunked first-pass reviews miss.

Usage:
    export SUBQ_API_KEY=...          # from subq.ai, never commit this
    python3 savant_review.py /path/to/repo [--max-chars 1000000]

Notes from real use:
- Savant is a reasoning model: max_tokens must be generous (16384 here)
  or the budget is spent thinking and the answer comes back empty.
- Treat findings as review leads, not truth: verify every claim against
  the code and a duplicate registry before reporting anything. In a
  target-discovery test Savant invented URLs/names, so nothing it
  nominates is trusted without a live check.
"""
import argparse
import json
import os
import sys
import time
import urllib.request

API_URL = "https://api.subq.ai/v1/chat/completions"
MODEL = "subq-savant-1.4"

PROMPT = """You are an independent second reviewer in a smart-contract security workflow.
Below is a repository's Solidity source concatenated into ONE request ({files} files, {chars} characters).

Review it as a whole, using cross-file context. Return:
1. Architecture map: main modules and how they interact.
2. Cross-contract trust assumptions and invariants a chunked review would likely miss.
3. Concrete security concerns grounded in the code shown (file + function).
   Do NOT invent findings; if a pattern is an intentional design choice, say so.
4. What to check next with tests/fuzzing.
Keep the final answer under 1200 words.
"""


def collect(root: str, max_chars: int) -> tuple[str, int, int]:
    paths = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in {".git", "node_modules", "mocks", "test", "tests"}]
        for name in sorted(filenames):
            if name.endswith(".sol"):
                paths.append(os.path.join(dirpath, name))
    parts, total, used = [], 0, 0
    for path in sorted(paths):
        text = open(path, encoding="utf-8", errors="replace").read()
        if total + len(text) > max_chars:
            continue
        rel = os.path.relpath(path, root)
        parts.append(f"\n===== FILE: {rel} =====\n{text}")
        total += len(text)
        used += 1
    return "".join(parts), used, total


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("repo", help="path to the repository to review")
    ap.add_argument("--max-chars", type=int, default=1_000_000)
    ap.add_argument("--max-tokens", type=int, default=16384)
    args = ap.parse_args()

    api_key = os.environ.get("SUBQ_API_KEY")
    if not api_key:
        print("Set SUBQ_API_KEY first (get a key at subq.ai).", file=sys.stderr)
        return 2

    source, files, chars = collect(args.repo, args.max_chars)
    if not files:
        print("No .sol files found under", args.repo, file=sys.stderr)
        return 2
    prompt = PROMPT.format(files=files, chars=chars) + source
    print(f"Sending {files} files, {chars} chars in one request...", file=sys.stderr)

    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": args.max_tokens,
    }).encode()
    req = urllib.request.Request(API_URL, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    })
    start = time.time()
    with urllib.request.urlopen(req, timeout=900) as resp:
        data = json.load(resp)
    elapsed = time.time() - start

    message = data["choices"][0]["message"].get("content")
    usage = data.get("usage", {})
    print(f"# Second review of {args.repo}\n")
    print(f"- Input: {files} files, {chars} chars, one request")
    print(f"- Model: {MODEL}; latency {elapsed:.1f}s; usage {usage}\n")
    print(message or "(empty answer — reasoning consumed max_tokens; raise --max-tokens)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
