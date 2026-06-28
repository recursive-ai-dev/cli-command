#!/usr/bin/env python3
"""Launch script — adds the project root to sys.path and runs main."""
import os
import sys

# Ensure the project root is on sys.path so that ``src.*`` imports work
# regardless of the current working directory.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from main import main  # noqa: E402

if __name__ == "__main__":
    main()