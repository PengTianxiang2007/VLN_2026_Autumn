from variants import PROMPTS


def edit(system, kind, variant):
    if kind not in ('initial', 'segment'):
        return system
    start, after = (('Look specifically for actual choices in this interval:', 'Prior notes can be wrong.')
                    if kind == 'initial' else ('Record actual junctions or choices of entrances in forks.', 'proof holds the ordered frame IDs'))
    assert system.count(start) == system.count(after) == 1
    i, j = system.index(start), system.index(after)
    assert i < j and system[j-1] == '\n'
    # Placement experiment: the same sentence is the only addition to
    # the fourth version's system text. Keep the user input unchanged.
    if variant.startswith('end_'):
        return system[:i] + system[j:] + '\n' + PROMPTS[variant]
    if variant.startswith('first_'):
        return PROMPTS[variant] + '\n' + system[:i] + system[j:]
    return system[:i] + PROMPTS[variant] + '\n' + system[j:]


def frame_schema(schema):
    fields = schema['properties']
    assert 'forks' in schema['required'] and 'forks' in fields
    item = dict(type='object', properties={'at': dict(type='integer')},
                required=['at'], additionalProperties=False)
    return dict(schema, properties=dict(fields, forks=dict(type='array', items=item)))
