"""One-switch handoff rule. Learn from a single randomized continuation per return."""

from core.evo_turnback.choice import COLD, WARM, sector

ANGLES = tuple(range(0, 181, 15))
# A prefix of H followed by C, or the reverse. Includes the two constants once.
RULES = tuple(tuple(int((b < cut) != flip) for b in range(13))
              for flip in (False, True) for cut in (range(14) if not flip else range(1, 13)))


def empty():
    return [0] * len(ANGLES)


def fit(bank):
    """Return one arm per angle. Prefer fewer H bins, then the smallest bit string."""
    if len(bank) != len(ANGLES) or not all(type(x) is int for x in bank):
        raise ValueError('Provide 13 integer sums')
    def key(bits):
        return (-sum(v * b for v, b in zip(bank, bits)), sum(bits), bits)
    return [(COLD, WARM)[b] for b in min(RULES, key=key)]


def draw(bank, beta, *, first, ticket):
    """Pass an independent uniform integer in 0..5. Return arm and probability in sixths."""
    if type(ticket) is not int or ticket not in range(6) or type(first) is not bool:
        raise ValueError('Expected a fresh ticket and a boolean first-block flag')
    if type(beta) is not int or beta not in ANGLES:
        raise ValueError('Expected the absolute final rotation in multiples of 15 degrees')
    prior = fit(bank)[beta // 15]
    other = WARM if prior == COLD else COLD
    swap = 3 if first else 2
    return (other, swap) if ticket < swap else (prior, 6 - swap)


def update(bank, observations):
    """Copy the state. Each observation is (beta, chosen input, probability in sixths, bit)."""
    fit(bank)
    new = list(bank)
    for beta, arm, p6, y in observations:
        if (type(beta) is not int or beta not in ANGLES or arm not in (COLD, WARM)
                or type(p6) is not int or p6 not in (2, 3, 4)
                or type(y) is not int or y not in (0, 1)):
            raise ValueError('Invalid logged handoff')
        sign = 1 if arm == WARM else -1
        new[beta // 15] += sign * (2*y - 1) * (12 // p6)
    return new


def decide(bank, *, frame, correction, cutoff=None):
    """Deploy without exploration. Reuse the frozen expert session API."""
    from core.evo_handback import Decision
    from core.evo_handoff.stream import sample_before
    if not isinstance(correction, str) or set(correction) - set('LRF') or 'F' not in correction:
        raise ValueError('Need a physical correction containing a forward action')
    cutoff = frame if cutoff is None else cutoff
    if type(frame) is not int or type(cutoff) is not int or not 0 < cutoff <= frame or frame < len(correction):
        raise ValueError('Expected absolute frame numbers through handoff')
    beta = sector(correction)[1]
    arm = fit(bank)[beta // 15]
    slots = tuple(sample_before(cutoff)) if arm == WARM else ()
    return Decision(frame, str(beta), beta, arm, slots)
