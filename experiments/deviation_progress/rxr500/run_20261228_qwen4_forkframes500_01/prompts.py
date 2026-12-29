RULE = '请在 forks 中记录本段出现分叉点的帧号。'


def edit(system, kind):
    if kind not in ('initial', 'segment'):
        return system
    start, after = (('Look specifically for actual choices in this interval:', 'Prior notes can be wrong.')
                    if kind == 'initial' else ('Record actual junctions or choices of entrances in forks.', 'proof holds the ordered frame IDs'))
    assert system.count(start) == system.count(after) == 1
    i, j = system.index(start), system.index(after)
    assert i < j and system[j-1] == '\n'
    return system[:i] + RULE + '\n' + system[j:]


def frame_schema(schema):
    fields = schema['properties']
    assert 'forks' in schema['required'] and 'forks' in fields
    item = dict(type='object', properties={'at': dict(type='integer')},
                required=['at'], additionalProperties=False)
    return dict(schema, properties=dict(fields, forks=dict(type='array', items=item)))
