"""Replay C04 with the two room exclusion rules using the frozen six-frame runner."""
from pathlib import Path
from ..run_20261130_c04_checkpoint_en6_01 import run as six_photo


if __name__ == "__main__":
    record = Path(__file__).resolve().parent
    six_photo.HERE = record
    six_photo.OUT = six_photo.ROOT / "outputs" / record.relative_to(six_photo.ROOT / "experiments")
    six_photo.main()
