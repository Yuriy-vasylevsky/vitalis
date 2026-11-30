"""Run from the project root with its existing Python environment."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from data_quality.cli import main
if __name__=='__main__':
    try:main()
    except Exception as error:
        print('Quality analysis stopped safely ('+type(error).__name__+'); no personal values printed.',file=sys.stderr);raise SystemExit(1)
