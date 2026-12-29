"""Launch the end-to-end model and frozen SPSA settings."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from g6.uci import main

if __name__ == '__main__':
    main(joint=True)
