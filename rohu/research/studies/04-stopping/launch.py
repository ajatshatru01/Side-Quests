"""Run the book checks in a separate interpreter before spawning match workers."""
from pathlib import Path
import subprocess
import sys

if __name__=='__main__':
    folder=Path(__file__).resolve().parent
    subprocess.run([sys.executable,'-c','import evaluation; evaluation.freeze()'],cwd=folder,check=True)
    subprocess.run([sys.executable,'evaluation.py'],cwd=folder,check=True)
