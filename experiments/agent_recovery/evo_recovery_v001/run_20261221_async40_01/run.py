import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from scripts.run_m192_recovery import main
from core.evo_recovery.m192_async import PassiveEpisode

if __name__ == '__main__':
    main(episode=PassiveEpisode)
