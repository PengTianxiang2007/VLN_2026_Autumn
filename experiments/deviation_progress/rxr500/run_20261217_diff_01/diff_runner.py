"""M13-diff uses the frozen M13 rules and a per-instance frame-difference bank."""
from lite import LocalViews, ROOT, SupportedOnline, cohort
from core.evo_recovery.diff_bank import DifferenceBank

VERSION = "M13-diff"


def attach_bank(prefix, instruction, budget):
    if prefix.rows or prefix.bank.frames:
        raise RuntimeError("Cannot replace an active memory")
    bank = DifferenceBank(instruction, budget)
    prefix.bank = prefix.adapter.memory = bank
    return bank


class DifferenceOnline(SupportedOnline):
    def __init__(self, instruction, expert, budget, ask, classify):
        super().__init__(instruction, expert, budget, "M13", ask, classify)
        self.bank = attach_bank(self.prefix, instruction, budget)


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

    if args.version != VERSION:
        raise ValueError(args.version)
    agent = DifferenceOnline(c['instruction'], args.expert, args.budget, ask, classify)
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
