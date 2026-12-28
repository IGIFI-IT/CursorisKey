"""Entry point used when PyInstaller builds a standalone binary."""

import sys

from cursoriskey.app import main

if __name__ == "__main__":
    sys.exit(main())
