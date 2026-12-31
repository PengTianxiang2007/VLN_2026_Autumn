"""Wall-clock times for interrupted V3-B attempts, independent of the evaluator."""
from datetime import datetime
import json
from math import isfinite


def _timestamp(value):
    if type(value) in (int, float) and isfinite(value) and value >= 0:
        return value
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
            if dt.tzinfo is not None:
                return dt.timestamp()
        except (ValueError, OverflowError, OSError):
            pass
    return None


def failure_times(attempt, failure):
    """Use the failed turn's own clock, never the time a later worker resumed."""
    start = _timestamp(failure.get('start'))
    end = _timestamp(failure.get('end'))
    if start is None:
        try:
            record = json.loads((attempt/'start.json').read_bytes())
            start = _timestamp(record.get('start', record.get('utc')))
        except (FileNotFoundError, json.JSONDecodeError):
            pass
    if end is None:
        alarm = max(attempt.glob('alarm-*'), default=None)
        if alarm:
            try:
                turn = json.loads((alarm/'turns.jsonl').read_bytes().splitlines()[-1])
                if turn.get('status') == 'failed':
                    end = _timestamp(turn.get('at'))
            except (FileNotFoundError, IndexError, json.JSONDecodeError):
                pass
    if start is not None and end is not None and end < start:
        end = None
    return start, end


def interruption_durations(folder, elapsed, *, now=None):
    """Return total wall time and one duration per prior failed attempt, in order."""
    prior = [failure_times(p.parent, json.loads(p.read_bytes()))
             for p in sorted(folder.glob('attempt-*/failure.json'))]
    digits = 2 if now is not None else 3
    if not prior:
        return round(elapsed, digits), ''
    finish = now if now is not None else json.loads((folder/'scored.json').read_bytes()).get('finished')
    first = prior[0][0]
    total = round(finish-first, digits) if first is not None and finish is not None and finish >= first else 'NA'
    segments = ' '.join(str(round(end-start, 3)) if start is not None and end is not None else 'NA'
                        for start, end in prior)
    return total, segments


def timed_attempt(parse_attempt):
    """Adapt the frozen efficiency collector, which treats a missing end as still running."""
    def parse(group, attempt, scored, failure, schedule, now):
        if scored or not failure:
            return parse_attempt(group, attempt, scored, failure, schedule, now)
        start, end = failure_times(attempt, failure)
        detail = dict(failure)
        if end is None:
            detail.pop('end', None)
        else:
            detail['end'] = end
        tables = parse_attempt(group, attempt, scored, detail, schedule, now)
        row = tables['episodes'][0]
        if start is None or end is None:
            row['elapsed_seconds'] = row['first_takeover_to_end_s'] = None
        else:
            row['elapsed_seconds'] = round(end-start, 5)
        return tables
    return parse
