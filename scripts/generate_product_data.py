"""Compatibility entry point for regenerating the fixed-seed two-catalog data."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.generate_dummy_data import main

if __name__ == "__main__":
    main()
