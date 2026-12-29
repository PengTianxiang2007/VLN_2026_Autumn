"""Materialize a single selected implementation. Input is a frozen M183 dev snapshot."""
import sys
from cohort_night import ROOT,OUT
from segment_read import SEGMENT
from legacy_prompts import STAGE

def render(base):
    assert base in ('M181','M188')
    s=(OUT/'m183_candidate.py').read_text()
    assert STAGE in s
    s=s.replace("BASE = 'M174'","BASE = '"+base+"'").replace("VERSION = 'M183'","VERSION = 'M189'\nFIXED_SPACING = True")
    refs='Frame start begins this segment. Earlier pictures are references; frame end is current.'
    current='The first image shows where this segment starts, the last where it ends.'
    assert refs in s
    s=s.replace(refs,current)
    assert SEGMENT in s
    s=s.replace('Show original language, the last observation and the last actual fork with its images.',
        'Keep the original goals, latest observation, branch and cited progress available.')
    plain='frames = sorted({start + round((end-start)*i/7) for i in range(8)})'
    line='    frames = structured.review_input(memory, actions, start, end, False)[0]'
    if base=='M181':
        s=s.replace(line,'    '+plain)
        s=s.replace('schema=followup_schema(len(data[\'goals\'])))',
            'schema=followup_schema(len(data[\'goals\'])),\n                          fixed_spacing=FIXED_SPACING)')
    else:
        s=s.replace('STAGE = ', '''# An earlier image may be an old witness, not the start of this action interval.
WITH_REFERENCES = SEGMENT.replace(
    "The first image shows where this segment starts, the last where it ends.",
    "Frame start begins this segment. Earlier pictures are references; frame end is current.")

STAGE = ''')
        s=s.replace(line,"    if memory['temporal'][-1]['verdict'] == 'off':\n    "+line+'\n    else:\n        '+plain)
        start=s.index('    follow = None')
        end=s.index('    return read',start)
        s=s[:start]+'''    followups = {}

    def read(ids, data):
        if 'words' in data:
            return initial(ids, data)
        # The image list determines which explanation to send. No earlier verdict
        # is included in the model input. Both requests use the same schema.
        has_prior_views = ids[0] < data['start']
        if has_prior_views not in followups:
            text = WITH_REFERENCES if has_prior_views else SEGMENT
            followups[has_prior_views] = qwen(port, folder, log, system=text,
                schema=followup_schema(len(data['goals'])), fixed_spacing=FIXED_SPACING)
        return followups[has_prior_views](ids, data)
'''+s[end:]
    assert 'fixed_spacing=FIXED_SPACING' in s
    compile(s,'route_review_interval.py','exec')
    return s

if __name__=='__main__':
    base=sys.argv[1]
    text=render(base)
    cli=ROOT/'scripts/run_memory_supervision.py'
    if sys.argv[2:]!=['write']:
        print(base,'length',len(text))
    else:
        old=cli.read_text()
        assert "'M174','M183'" in old
        (ROOT/'core/evo_recovery/route_review_interval.py').write_text(text)
        cli.write_text(old.replace("'M174','M183'",repr(base)+",'M189'"))
