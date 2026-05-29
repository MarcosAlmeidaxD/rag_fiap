"""Convenience entry: run Streamlit app."""
import subprocess
import sys

if __name__ == "__main__":
    subprocess.run(
        [sys.executable, "-m", "streamlit", "run", "interfaces/streamlit_app.py"],
        check=True,
    )
