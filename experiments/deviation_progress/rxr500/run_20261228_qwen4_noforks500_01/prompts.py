def edit(system, kind):
    if kind not in ('initial', 'segment'):
        return system
    start, after = (('Look specifically for actual choices in this interval:', 'Prior notes can be wrong.')
                    if kind == 'initial' else ('Record actual junctions or choices of entrances in forks.', 'proof holds the ordered frame IDs'))
    assert system.count(start) == system.count(after) == 1
    i, j = system.index(start), system.index(after)
    assert i < j and system[j-1] == '\n'
    return system[:i] + system[j:]


def no_fork_schema(schema):
    assert 'forks' in schema['required'] and 'forks' in schema['properties']
    assert schema['additionalProperties'] is False
    return dict(schema, required=[name for name in schema['required'] if name!='forks'],
                properties={k:v for k,v in schema['properties'].items() if k!='forks'})
