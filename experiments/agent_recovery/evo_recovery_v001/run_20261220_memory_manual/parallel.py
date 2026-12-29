import sys,signal
import manual as m
def cards():
    m.l.check_gpu(2,38000)
    for i in (5,7):m.l.check_gpu(i,30000)
    return 2,[5,7]
signal.signal(signal.SIGTERM,m.l.terminate)
key=sys.stdin.readline().strip()
if not key:raise ValueError('Missing credential')
m.register()
m.COHORTS={'extra200_parallel':'r2r'}
m.cards=cards
m.main(key)
