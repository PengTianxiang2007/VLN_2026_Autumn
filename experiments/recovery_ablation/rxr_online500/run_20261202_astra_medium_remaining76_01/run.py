from pathlib import Path

from ..run_20261202_astra_medium50_01 import run as prior


if __name__ == '__main__':
    prior.launch(Path(__file__).resolve().parent, slots=15, completed_run=prior.OUT)
