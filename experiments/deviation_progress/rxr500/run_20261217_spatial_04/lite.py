"""An adapter for the frozen M12–M14 rules, removing the second vision model."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.with_name("run_20261217_spatial_02")
sys.path.insert(1, str(BASE))
from context_api import cohort, sources, ROOT
from core.evo_recovery.local_views import local_view
from run_supported import SupportedOnline
from extract import read_front

OUT = cohort.OUT.with_name(HERE.name)
RULES = ('M12', 'M13', 'M14')
PRIMARY = 'M13'


class LocalViews:
    """Read only through the current review, using the same gray frame as optical flow."""
    def __init__(self, folder):
        self.folder = Path(folder)
        self.end = -1

    def __call__(self, i, selected):
        if not 0 <= i <= self.end:
            raise ValueError("Out-of-prefix frame")
        gray, _ = read_front(self.folder, i, False)
        return gray, local_view(gray) if selected else None


def evaluate(c, args):
    """Single chronological replay. Only the local Qwen endpoint is required."""
    import time
    import numpy as np
    from PIL import Image
    from run_recording import Reader, Judge, stage, base, transfer, run

    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    log = out / 'requests.jsonl'
    address = f'http://127.0.0.1:{args.port}/v1/chat/completions'
    reader = Reader('1', address, c, log)
    reader.http = transfer.LongAnswer(reader.http)
    judge = Judge(address, base.image, log)
    folder = ROOT / c['capture']
    image = LocalViews(folder)

    def thumbnail(i):
        if not 0 <= i <= reader.end:
            raise ValueError("Out-of-prefix thumbnail")
        with Image.open(folder / f'{i:04d}.png') as im:
            rgb = im.convert('RGB').resize((48, 36), Image.Resampling.BOX)
            return np.asarray(rgb, dtype=np.float32)

    def ask(ids, t, job, prompt, context):
        if not 0 <= min(ids) <= max(ids) == t <= reader.end:
            raise ValueError("Out-of-prefix question")
        return judge.ask(c, ids, t, job, prompt, context)

    def classify(t, ids):
        if not 0 <= min(ids) <= max(ids) == t == reader.end:
            raise ValueError("Out-of-prefix STOP")
        return stage(c, base.image, address, log, t, ids)

    rule = args.version.removesuffix('-lite')
    if rule not in RULES:
        raise ValueError(rule)
    agent = SupportedOnline(c['instruction'], args.expert, args.budget, rule, ask, classify)
    start = time.monotonic()
    first = None
    for window in run(reader):
        t = image.end = window['end']
        assert t == reader.end
        step = agent.advance(window, c['actions'][window['start']:t], image, thumbnail)
        base.log(out / 'decisions.jsonl', step)
        if step['alarm'] and first is None:
            first = step
            base.write(out / 'first_alarm_context.json', agent.bank.handoff_context())
            if args.until_first:
                break
    base.write(out / 'result.json', dict(version=args.version, expert=args.expert, first=first,
               elapsed=time.monotonic() - start, finished=cohort.now(), inputs=agent.prefix.rows,
               memory=agent.bank.snapshot()))
