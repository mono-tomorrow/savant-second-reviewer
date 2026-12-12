#!/usr/bin/env python3
"""Savant provider wrapper: prompt on stdin, answer on stdout.

Used to plug SubQ Savant 1.4 into an agent workflow as an answer provider.
max_tokens defaults to 8192 because Savant reasons before answering;
smaller budgets return empty content.

Usage:
    export SUBQ_API_KEY=...
    echo "your question" | python3 savant_answer.py
"""
import json
import os
import sys
import urllib.request

API_URL = "https://api.subq.ai/v1/chat/completions"
MODEL = "subq-savant-1.4"


def main() -> int:
    api_key = os.environ.get("SUBQ_API_KEY")
    if not api_key:
        print("Set SUBQ_API_KEY first (get a key at subq.ai).", file=sys.stderr)
        return 2
    prompt = sys.stdin.read().strip()
    if not prompt:
        print("No prompt on stdin.", file=sys.stderr)
        return 2
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": int(os.environ.get("SUBQ_MAX_TOKENS", "8192")),
    }).encode()
    req = urllib.request.Request(API_URL, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    })
    with urllib.request.urlopen(req, timeout=840) as resp:
        data = json.load(resp)
    print(data["choices"][0]["message"].get("content") or "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
