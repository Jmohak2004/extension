"""Module entrypoint for running ARIA via python -m aria."""

import sys

from aria.cli.main import app


KNOWN_COMMANDS = {"run", "history"}


def main() -> None:
    args = sys.argv[1:]
    if args:
        first = args[0]
        if first not in KNOWN_COMMANDS and first not in {"-h", "--help"}:
            # Preserve simple usage: python -m aria "my task"
            sys.argv = [sys.argv[0], "run", *args]
    app()


if __name__ == "__main__":
    main()
