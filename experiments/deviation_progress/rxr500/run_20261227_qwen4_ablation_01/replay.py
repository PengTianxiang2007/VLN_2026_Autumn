"""Each worker sees only observations and the memory module retained by its arm."""
from context import ready,engine

if __name__=='__main__':
    assert ready()
    engine.main()
