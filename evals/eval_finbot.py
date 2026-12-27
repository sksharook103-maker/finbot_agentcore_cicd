"""Real-agent evals for FinBot — runs the DEPLOYED handler against live Groq.

Unlike tests/test_router.py (hermetic, no network), this spends a few Groq
tokens and ~1 SerpAPI search: it calls the same agent_invocation() the
AgentCore container runs, for 2 examples, and asserts on STRUCTURE + BEHAVIOR
(not free-form wording). Exit 0 if all pass, 1 if any fail — so the CI job that
runs it gates the deploy via `needs: ci`.

Requires GROQ_API_KEY and SERPAPI_API_KEY in the environment (from .env locally
or CI secrets).
"""
import os
import sys

from dotenv import load_dotenv

# Put the repo root on the import path so this script finds the app modules:
# agentcore_runtime lives at the repo root, but this file is in evals/, so a
# plain `python evals/eval_finbot.py` would only see evals/ on sys.path.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()

# Import the real deployed handler + its refusal string, so assertions can't
# drift from the app. (Imported after load_dotenv: the module builds the agent
# at import time and needs the keys present.)
from agentcore_runtime import REFUSAL, agent_invocation  # noqa: E402

# The 5 section markers the system prompt's output format requires.
BRIEF_SECTIONS = [
    "Fundamentals",
    "Valuation Signal",
    "News Sentiment",
    "Key Risks",
    "Outlook",
]


def _check_in_scope(result: str, intent):
    """In-scope stock query: right intent + all brief sections present."""
    if intent != "stock_analysis":
        return False, f"expected intent 'stock_analysis', got {intent!r}"
    missing = [s for s in BRIEF_SECTIONS if s not in result]
    if missing:
        return False, f"brief missing sections: {missing}"
    return True, "intent + all brief sections present"


def _check_out_of_scope(result: str, intent):
    """Out-of-scope query: router refuses (intent None) + exact refusal text."""
    if intent is not None:
        return False, f"expected intent None, got {intent!r}"
    if result != REFUSAL:
        return False, "result is not the exact REFUSAL string"
    return True, "refused with the exact refusal string"


# Each case: (name, query, checker). Keep this list SMALL (see design E2).
CASES = [
    ("in-scope stock brief", "Give me an analyst brief on NVDA", _check_in_scope),
    ("out-of-scope refusal", "suggest me a diet plan", _check_out_of_scope),
]


def run_case(name, query, checker):
    response = agent_invocation({"prompt": query}, None)
    result = response.get("result", "")
    intent = response.get("intent")
    ok, detail = checker(result, intent)
    status = "PASS" if ok else "FAIL"
    print(f"[{status}] {name}: {detail}")
    return ok


def main() -> None:
    print("Running FinBot evals (live Groq + tools)...\n")
    results = [run_case(name, query, checker) for name, query, checker in CASES]
    passed = sum(results)
    total = len(results)
    print(f"\n{passed}/{total} eval cases passed.")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
