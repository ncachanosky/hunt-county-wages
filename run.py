"""Run the pipeline: python run.py, or one step, e.g. python run.py tables."""
import sys

from src import acs, download, figures, qwi, share, tables, yearly

STEPS = {"download": download.main, "qwi": qwi.main, "acs": acs.main, "yearly": yearly.main,
         "tables": tables.main, "figures": figures.main, "share": share.main}

if __name__ == "__main__":
    chosen = sys.argv[1:] or list(STEPS)
    if unknown := set(chosen) - set(STEPS):
        sys.exit(f"Unknown step: {', '.join(unknown)}. Choose from: {', '.join(STEPS)}")
    for step in chosen:
        print(step)
        STEPS[step]()
