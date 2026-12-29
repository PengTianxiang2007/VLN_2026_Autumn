"""Update this run only, without replacing other experiments' notes."""
from pathlib import Path
import os,sys
here=Path(__file__).resolve().parent
root=here.parents[3]
for path in (root/'docs/STATUS.md',root/'experiments/README.md',here.parent.parent/'README.md',here.parent/'README.md'):
    current=path.read_text()
    url=os.path.relpath(here/'README.md',path.parent)
    line=f'2026-12-17 · [OpenNav-100 开发与 RxR F 验证]({url}) '+sys.argv[1]
    lines=current.splitlines(keepends=True)
    i=next((i for i,l in enumerate(lines) if l.startswith('2026-12-17 · [OpenNav-100 开发与 RxR F 验证]('+url+')')),None)
    if i is None:lines.insert(2,line+'\n\n')
    else:lines[i]=line+'\n'
    path.write_text(''.join(lines))
