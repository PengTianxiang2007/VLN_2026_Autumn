"""Replay the exact same archived Qwen responses with no learned view features.

Inputs exclude outcome files and simulator states. Each result includes only
decision and accounting fields plus a separate list of putative revisits.
"""
import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np

from lite import BASE, OUT, HERE, RULES, PRIMARY, cohort, sources, local_view
from adapter import Responses
from policy_runtime import Prefix
from support_report import verify
from supported import PANEL, apply
from measure import choice, bills
from analysis_io import save
from context_api import read

CONTROL = PRIMARY + '_no_link'


class FreshReplies:
    """Use only the paired reader's saved, fully specified questions."""
    def __init__(self, key):
        raw = read(cohort.OUT/'binary'/(key+'.json'))
        self.answers = {(q['t'],q['job']):q for q in raw['requests']}
        self.expected = raw['uses']['local']
        self.used = []
        self.stop = read(cohort.OUT/'stage'/(key+'.json'))['stage']
        self.stop_used = False
        self.active = -1
        self.stage_ids = None
        if self.stop is not None:
            events = sources.events(cohort.OUT/'stage'/(key+'.jsonl'))
            self.stage_ids = events[-1]['ids']

    def ask(self, ids, t, job, prompt, context):
        q = self.answers[t, job]
        assert max(ids) == t <= self.active and q['ids'] == ids
        assert q['prompt'] == prompt and q['text'] == context
        self.used.append([t,job])
        return q['margin']

    def stage(self, t, ids):
        assert t == self.active == self.stop['t'] and ids == self.stage_ids
        assert not self.stop_used
        self.stop_used = True
        return self.stop

    def check(self):
        assert self.expected == self.used and self.stop_used == (self.stop is not None)


def inputs(group):
    if group == 'F':
        seal = read(BASE/'paired_sealed.json')
        assert len(seal['front']) == 300
        for key, digest in seal['front'].items():
            p = cohort.OUT/'rgb'/(key+'.json')
            assert cohort.sha(p) == digest
            yield key, read(p)
    else:
        yield from sources.fronts(group)


def one(job):
    group, key, c, cost, versions = job
    expert = sources.expert(key)
    name = key + '.json'
    if group == 'F':
        store = cohort.OUT
        raw = read(store/'json_pass'/name)
        trace = read(store/'traces'/name)
        before = trace['original']
        cost = trace['cost']['local']
        features = store/'features'
    else:
        raw = sources.source(group,key)
        before = read(sources.DEST/'traces'/group/name)['records']
        features = sources.DEST/'features'/group
    # np.load is lazy. Read only gray, never features, depth, poses or outcomes.
    with np.load(features/(key+'.npz')) as f:
        gray = f['gray']
    base = choice(before, expert, key, 'v106', group, cost)
    reps = {r['t']:r for r in raw['extra']['repeat']}
    budget = 200 if group == 'F' and expert == 'asena' else 500
    records = []
    for allow_links in (True, False):
        replies = FreshReplies(key) if group == 'F' else Responses(group,key)
        stepper = Prefix(c['instruction'], expert, budget, replies.ask, replies.stage)

        def image(i, selected):
            if not 0 <= i <= replies.active:
                raise ValueError("Reading outside current prefix")
            if not selected:
                return gray[i], None
            # Zero self-similarity disables all nonlocal associations. It still
            # creates views, places and physical visits at identical boundaries.
            desc = local_view(gray[i]) if allow_links else np.zeros(1, dtype=np.float32)
            return gray[i], desc

        for w in raw['windows']:
            t = replies.active = w['end']
            stepper.advance(w, c['actions'][w['start']:t], image, reps.get(t))
        if group == 'F':
            replies.check()
        events = [[e['frame'], e['t']] for e in stepper.bank.events if e['kind']=='revisit']
        if allow_links:
            links = events
            rules = {v+'-lite':PANEL[v] for v in versions}
        else:
            assert not events
            rules = {CONTROL:PANEL[PRIMARY]}
        for v in rules:
            r = choice(stepper.rows, expert, key, v, group, cost, rules, apply)
            r.update(parent=base['first'], parent_early=base['early'],
                     with_five=int(r['early'] and c['actions'][r['first']:].count(1)>=5))
            records.append(r)
    return key, records, links


def snapshot(path, data, as_json=False):
    temp = path.with_suffix('.tmp')
    if as_json:
        temp.write_text(json.dumps(data, separators=(',',':'), allow_nan=False))
    else:
        save(temp,data)
    if path.exists():
        if cohort.sha(path) != cohort.sha(temp):
            raise RuntimeError('Archived prediction differs')
        temp.unlink()
    else:
        temp.replace(path)


def predict(group):
    verify()
    versions = RULES
    if group != 'open':
        from admission import check
        versions = check()['admitted']
        if not versions:
            raise RuntimeError('No admitted simplified observer')
    if group == 'F':
        assert not (BASE/'both_sealed.json').exists()
        assert len(list((cohort.OUT/'traces').glob('*.json'))) == 300
    costs = bills(group)
    jobs = [(group,k,c,costs[k,'local'] if costs else None,versions) for k,c in inputs(group)]
    n = 200 if group == 'open' else 300
    assert len(jobs) == n
    rows, links = [], {}
    with ProcessPoolExecutor(5) as pool:
        for i,(key,items,visits) in enumerate(pool.map(one,jobs),1):
            if i % 50 == 0:
                print(cohort.now(),group,i,flush=True)
            assert key not in links
            rows.extend(items)
            links[key] = visits
    assert len(links) == n and len(rows) == n*(len(versions)+1)
    tab, loc = OUT/f'blind_{group}.csv', OUT/f'links_{group}.json'
    snapshot(tab, rows)
    snapshot(loc, links, True)
    seal = dict(group=group, predictions=cohort.sha(tab), links=cohort.sha(loc),
                rule=cohort.sha(HERE/'admission.json') if group!='open' else None)
    lock = HERE/f'predictions_{group}.json'
    if not lock.exists():
        cohort.once(lock,dict(created=cohort.now(),**seal))
    assert all(read(lock)[k]==v for k,v in seal.items())
    print(cohort.now(),'fixed',group,len(jobs),flush=True)


if __name__ == '__main__':
    for g in sys.argv[1:]:
        if g not in ('open','D','E','F'):
            raise ValueError(g)
        predict(g)
