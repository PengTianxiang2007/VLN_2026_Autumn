"""Use the frozen E sources, with explicitly named local extensions."""
import importlib.util
from pathlib import Path
import sys

LOCAL = Path(__file__).resolve().parent
E = LOCAL.parent
sys.path.insert(1, str(E))
from cohorts import PREVIOUS, PREVIOUS_OUT, OUT, GUARD, ROOT, read, sha, once, now


def load(directory, name):
    spec = importlib.util.spec_from_file_location('frozen_' + name, directory / (name+'.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
