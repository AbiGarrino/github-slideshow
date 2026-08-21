#!/usr/bin/env python3
"""Entry point: python3 visos.py <command>"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from visos.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
