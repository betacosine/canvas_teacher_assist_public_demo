"""Console entry point: launch the Streamlit app.

Run either:
    streamlit run home.py
or:
    python main.py
"""
import subprocess
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent / "home.py"


def main() -> None:
    subprocess.run(["streamlit", "run", str(HOME)], check=True)


if __name__ == "__main__":
    sys.exit(main())
