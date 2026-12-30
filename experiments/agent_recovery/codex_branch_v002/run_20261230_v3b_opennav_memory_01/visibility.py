"""Restrict the Recovery reader. Never edit the MDW writer or its on-disk snapshot."""
from copy import deepcopy
import re

from core.evo_recovery.memory import save
from scripts.v3b_pool.agents import PooledAgent
from scripts.v3b_pool.sessions import PooledEpisode
from prepare import ARMS

TEMPORAL = ('start','end','stop','executed','views','forks','fact','evidence',
            'verdict','alarm','reason','requests','approach_views')
ARRIVAL = ('frame','verdict','stage','assessment','goal')


def original_spans(instruction):
    """A static index for the handoff tool. No monitor input, cuts or inferred progress."""
    return re.split(r'(?<=[.!?;。！？；])\s+',instruction.strip())


def filtered(data, names):
    return {k:deepcopy(data[k]) for k in names if k in data}


def expose(prefix, instruction, arm):
    keep = ARMS[arm]
    state = filtered(prefix.state, ('current_frame','alarm_frame','proposed_stop'))
    state['original_instruction'] = instruction
    bank = {}
    if 'spatiotemporal' in keep:
        timeline = []
        for r in prefix.memory['spatiotemporal']:
            # Every interval carries another copy of progress.proof.
            row = filtered(r, TEMPORAL)
            row['errors'] = [s for s in r.get('errors',[]) if 'proof' not in s]
            timeline.append(row)
        bank['spatiotemporal'] = timeline
        if 'unreviewed' in prefix.memory:
            bank['unreviewed'] = filtered(prefix.memory['unreviewed'],('start','end','executed'))
        state['recent_executed'] = prefix.state['recent_executed']
    else:
        prefix.moves = ''
    if 'progress' in keep:
        p = prefix.memory['progress']
        # observation and arrival.cue mirror timeline facts. Do not reintroduce them.
        progress = filtered(p, ('goals','current','proof'))
        progress['instruction'] = instruction
        if 'arrival' in p:
            progress['arrival'] = filtered(p['arrival'], ARRIVAL)
        bank['progress'] = progress
    else:
        # The executor normally dereferences the 1-based goal in the progress
        # bank. Use only raw instruction spans for this internal suffix splice.
        progress = dict(instruction=instruction, goals=original_spans(instruction))
    if bank:
        state['memory'] = bank
    prefix.memory, prefix.progress = bank, progress
    prefix.rows = bank.get('spatiotemporal',[])
    prefix.state = state


def field_guide(arm):
    text = ('Frame 0 is the initial front view. All frame IDs are absolute. '
            'F<n> identifies a shown image. Only supplied fields are available. '
            'An omitted field does not imply that anything happened or was completed.')
    if arm=='no_spatiotemporal':
        text += (' Memory contains only progress. Goals are 1-based original spans. '
                 'proof gives one claimed frame per completed leading goal. current is the next '
                 'goal or null. arrival, when present, is a STOP opinion. Stage A means more '
                 'walking on route, B near goal, C off route or stuck, D overshot.')
    elif arm=='no_progress':
        text += (' Memory contains only spatiotemporal reviews. start/end are frame boundaries. '
                 'executed covers attempts between them (F up to 25 cm, L/R turn 15 degrees). '
                 'stop is a proposed STOP. views are review frames. fact is an observation with '
                 'evidence frame. verdict is ok/off/unclear. alarm marks a trigger. reason is '
                 'route/stop or null. errors are validation flags. requests counts STOP queries. '
                 'approach_views are closer review frames. forks lists junction updates. at is a '
                 'view of the choice. exits describe paths, choice indexes the path taken from 1, '
                 'via is later evidence. choice=via=0 means unresolved. Repeated at updates '
                 'the same record.')
    elif arm!='neither':
        raise ValueError(arm)
    return text+' All opinions can be wrong.'


def prompts_for(original, arm):
    prompts = dict(original)
    if 'spatiotemporal' not in ARMS[arm]:
        prompts['review'] = prompts['review'].replace(
            'unreviewed records any actions after the last review. recent_executed is the tail of the movement history. ', '')
        prompts['select'] = prompts['select'].replace(
            'A recorded fork is a hint, not a position guarantee. ', '')
    if 'progress' not in ARMS[arm]:
        prompts['execute'] += (' For handoff, index resume_goal using the supplied instruction_spans, '
                               'numbered from 1. These are literal spans split only by punctuation '
                               'in the original instruction. Determine the remaining portion yourself.')
    return prompts


class AblationEpisode(PooledEpisode):
    def _monitor(self, restored=None):
        super()._monitor(restored)
        self.strong.original = self.world.instruction


class AblationAgent(PooledAgent):
    def __init__(self, work, prompts, broker, lane, *, arm):
        self.arm = arm
        super().__init__(work, prompts, broker, lane)

    def review(self, review, trace):
        expose(review, self.original, self.arm)
        # The same prior Codex handoffs are available in all arms. They come
        # exclusively from this episode's own completed actions, outside MDW.
        if self.handbacks:
            review.state['earlier_handoffs'] = self.handbacks.copy()
        folder = trace.root/f'alarm-{self.count+1:03d}'
        save(folder/'recovery_input.json',review.state)
        return super().review(review, trace)

    def recover(self, loop, folder):
        # Explicit frame requests read raw images only. No unfiltered live lookup.
        loop.live_memory = loop.review.memory
        return super().recover(loop, folder)

    def _stage(self, loop, folder, stage, prompt, state, *, explicit_views=False):
        if stage=='execute' and 'progress' not in ARMS[self.arm]:
            state = dict(state, instruction_spans=original_spans(self.original))
        save(folder/(stage+'_input.json'),state)
        return super()._stage(loop, folder, stage, prompt, state, explicit_views=True)
