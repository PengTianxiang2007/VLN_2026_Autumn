from pathlib import Path
import os, sys

here = Path(__file__).resolve().parent
root = here.parents[3]
for p in (root/'docs/STATUS.md', root/'experiments/README.md', here.parent.parent/'README.md', here.parent/'README.md'):
    link = os.path.relpath(here/'README.md', p.parent)
    line = '2026-12-21 · [StreamVLN + M192 异步监督，关闭 Recovery]('+link+') '+sys.argv[1]+'\n'
    lines = p.read_text().splitlines(True)
    lines = [l for l in lines if here.name not in l]
    if lines[2].strip():
        lines.insert(2, '\n')
    lines.insert(2, line)
    p.write_text(''.join(lines))
