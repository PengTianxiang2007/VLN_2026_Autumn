"""Entry point for a leased pair of FP8 GPUs."""
from context import engine, ready

if __name__=='__main__':
    assert ready()
    engine.main()
