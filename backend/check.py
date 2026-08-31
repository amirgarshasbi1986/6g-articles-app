"""CLI: python -m backend.check [--live]

Prints whether the database, Ollama daemon, and llama model are usable.
--live sends one short generate request (slow on CPU, proves inference).
"""
from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check 6G Telecom local services")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run a short Llama generate (proves the model actually answers)",
    )
    args = parser.parse_args(argv)
    from backend.status import print_report
    return print_report(live_llama=args.live)


if __name__ == "__main__":
    sys.exit(main())
