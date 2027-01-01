"""Isolated no-RSI interventions for the v004 pool. No shared classes are patched."""
from copy import deepcopy
from time import perf_counter

from core.evo_recovery import ACTIONS
from core.evo_recovery.branch_recovery import BranchRecovery, FIELDS
from core.evo_recovery.codex_branch import CodexFailure, compact, log, text_input
from core.evo_recovery.memory import save
from core.evo_recovery.parallel_branch import ParallelMDW
from core.evo_recovery.prompt_branch import PromptAgent, PromptGate
from core.recovery_harness import image_part
from scripts.v3b_api_pool import ApiEpisode

ARMS = ('A1', 'A2', 'A3', 'A4', 'B1', 'B2', 'B3')
SELECT = """Inspect the current view first. Use observe and turn in place as needed.
Use the original instruction, actual movement, prior views and previous handbacks to
find the first unresolved wrong choice or premature stop. For uncertain, investigate
without assuming a wrong turn. Distinguish the exit needed there from the path back
to the junction. Compare the approach and exit, treating recorded forks as hints.
Each motion returns one view per step, last is current. Call choose_recovery once
and end this turn. No forward or handoff yet. moves_left reserves the last action
for the expert.
"""
REWRITE = SELECT + """This condition always uses rewrite. Supply mode=rewrite, fork_frame=-1
and reason=visible, hidden, or distant_ambiguous as appropriate. Even if the needed
branch is hidden, choose the best direction and an unambiguous route toward it.
You may orient, but all forward motion belongs to the restarted navigation expert."""
BACKTRACK = SELECT + """Use physical takeover whenever you can identify a missed junction,
even if its correct branch is visible now. Inspect a historical view strictly before
the pause at the actual missed junction. Supply mode=takeover, that fork_frame and
reason=visible, hidden, or distant_ambiguous. Only for a premature stop on the right
route (reason=early_stop) or when no earlier return anchor can be identified after
inspection (reason=no_anchor), use mode=rewrite with fork_frame=-1. For no_anchor,
view at least one frame before the pause when one exists. Never invent an anchor.
Give the required exit or continuation in branch."""
BRIDGE = """For rewrite when the branch is hidden, align toward the first reachable
waypoint along the route to it. Give a bridge starting from a visible landmark
in this view, so the expert can continue toward the hidden branch.
"""
NO_VETO = """In this condition every alert requires intervention, including a reviewed
false alarm (forced_false_alarm). When the expert was on route, preserve the task with
the smallest necessary restart and an appropriate continuation from the current view.
When a proposed STOP appeared correct, preserve the original stopping requirement.
You must still choose and execute a recovery as instructed below.
"""
FULL = """Take permanent control of navigation from this actual pause. Complete the
original instruction yourself. Reuse observations from this conversation. Inspect
the current view before acting and use observe for any earlier views. You may turn,
walk forward, backtrack, or stop. Forward attempts can fail. Check the returned
views. A left/right turn is 15 degrees and a forward attempt is up to 25 cm.
You cannot hand control back. Use stop(frame=current_frame) at the requested
destination. moves_left includes the STOP action. Each action counts and exhausting
the budget without STOP fails. Use a single tool per response until the end."""

def prompts_for(arm, prompts):
    """Derive effective instructions once, independently for each client."""
    p = dict(prompts)
    if arm == 'A2':
        p['select'] = REWRITE
    elif arm == 'A3':
        p['select'] = BACKTRACK
    elif arm == 'B3' and not p['select'].startswith(NO_VETO):
        p['select'] = NO_VETO + p['select']
    elif arm == 'A4':
        p['execute'] = FULL
    if arm in ('A2','A3') and not p['execute'].startswith(BRIDGE):
        p['execute'] = BRIDGE + p['execute']
    return p


def recovery_tools(arm, original):
    tools = deepcopy(original)
    by_name = {v['function']['name']:v['function'] for v in tools}
    if arm == 'A4':
        by_name['forward']['description'] = 'Try count forward actions. Receive one image per attempt.'
        tools = [t for t in tools if t['function']['name'] in ('observe','turn','forward')]
        tools.append(dict(type='function',function=dict(name='stop', strict=False,
            description='End navigation now by executing STOP at the latest observed frame.',
            parameters=dict(type='object',properties=dict(frame=dict(type='integer',minimum=0)),
                            required=['frame'],additionalProperties=False))))
    if arm in ('A2','A3'):
        choose = by_name['choose_recovery']
        fields = choose['parameters']['properties']
        if arm == 'A2':
            choose['description'] = 'Commit to a rewrite using fork_frame=-1. State the required branch.'
            fields['mode']['enum'] = ['rewrite']
            fields['fork_frame']['enum'] = [-1]
            tools = [t for t in tools if t['function']['name'] != 'forward']
        else:
            choose['description'] = ('Take over at an inspected historical anchor. Use rewrite with '
                                     'fork_frame=-1 only for early_stop or no_anchor.')
            fields['reason']['enum'] += ['early_stop','no_anchor']
    return tools


class FixedChoice:
    """Vary the admission rule only. Use v004's actual observations, motions and handoff."""
    def __init__(self, loop, arm):
        self.loop, self.arm = loop, arm

    def __getattr__(self, key):
        return getattr(self.loop, key)

    def dispatch(self, name, args):
        if self.arm == 'A2' and name == 'forward':
            raise ValueError('Rewrite only. Leave forward motion to the expert.')
        if name != 'choose_recovery':
            return self.loop.dispatch(name, args)
        fields = FIELDS[name]
        if (not isinstance(args,dict) or args.keys()!=fields.keys()
                or any(type(args[k]) is not str for k in ('mode','reason','branch'))
                or type(args['fork_frame']) is not int or not args['branch'].strip()):
            raise ValueError('Provide mode, reason, a nonempty branch, and integer fork_frame.')
        if self.choice or self.result is not None or self.trace.frame not in self.seen:
            raise ValueError('Choose once, after viewing the current frame.')
        mode, reason, at = args['mode'], args['reason'], args['fork_frame']
        choice = dict(args, frame=self.trace.frame)
        if self.arm == 'A3' and mode == 'rewrite':
            if reason not in ('early_stop','no_anchor') or at != -1:
                raise ValueError('Fallback requires early_stop or no_anchor with fork_frame=-1.')
            if reason == 'early_stop' and not self.review.state['proposed_stop']:
                raise ValueError('There was no proposed STOP. Find the anchor or use no_anchor.')
            if (reason == 'no_anchor' and self.review.frame > 0
                    and not any(i < self.review.frame for i in self.seen)):
                raise ValueError('Inspect at least one frame before the pause to check for an anchor.')
            choice['fallback_reason'] = reason
        else:
            required = 'rewrite' if self.arm == 'A2' else 'takeover'
            if mode != required or reason not in fields['reason']['enum']:
                raise ValueError(f'Choose {required} with an appropriate visibility reason.')
            if mode == 'rewrite' and at != -1:
                raise ValueError('Use fork_frame=-1 for rewrite.')
            if mode == 'takeover' and (not 0 <= at < self.review.frame or at not in self.seen):
                raise ValueError('Inspect the missed junction strictly before the pause.')
        self.loop.choice = choice
        return dict(choice, moves_left=self.remaining), []


class ArmMonitor(ParallelMDW):
    arm = None

    def check(self, plan, *, force=False):
        rows = super().check(plan, force=force)
        if not rows:
            return []
        source = {'B1':'stop','B2':'route'}.get(self.arm)
        enabled = [r for r in rows if source is None or r['reason']==source]
        def windows(items):
            return [dict(frame=r['observed_at'], source=r['reason']) for r in items]
        self.trace.event('alarm_batch', frame=self.trace.frame, windows=windows(rows),
                         enabled=windows(enabled), proposed_stop=plan['actions'][0]=='stop')
        return enabled


class ArmEpisode(ApiEpisode):
    def _monitor(self, restored=None):
        self.monitor = ArmMonitor(self.trace, self.world.instruction, self.local)
        self.monitor.arm = self.arm
        self.control = PromptGate(self.monitor, self.strong)

    def _decide(self, plan, reviews, locked):
        if self.arm == 'A1':
            self.strong.restart_instruction = plan['instruction']
        if self.arm == 'B3' and locked['verdict']=='false_alarm':
            # The review artifact and inference event retain the true veto decision.
            locked = dict(locked, verdict='forced_false_alarm')
        return super()._decide(plan, reviews, locked)


class FullLoop(BranchRecovery):
    """A4 uses all remaining steps, including STOP. No expert or supervisor drives this leg."""
    @property
    def remaining(self):
        return self.trace.left

    def dispatch(self, name, args):
        if self.result is not None:
            raise ValueError('Navigation already ended.')
        if name not in ('observe','turn','forward','stop'):
            raise ValueError('Only observe, turn, forward and stop are available.')
        if not isinstance(args,dict):
            raise ValueError('Supply a JSON object.')
        if name == 'observe' and not args.get('frames'):
            raise ValueError('Choose 1-8 explicit frame IDs.')
        if name == 'stop':
            if (set(args)!= {'frame'} or type(args['frame']) is not int
                    or args['frame']!=self.trace.frame or self.trace.frame not in self.seen):
                raise ValueError('Observe the latest frame and supply its number.')
            self.execute('stop')
            self.result = dict(reason='external_stop', frame=self.trace.frame)
            return self.result, []
        result, images = super().dispatch(name,args)
        if self.remaining == 0:
            self.result = dict(reason='budget', frame=self.trace.frame)
        return result, images


def full_stage(agent, loop, folder):
    folder.mkdir()
    loop.seen.update(loop.review.seen)
    # BranchRecovery uses the takeover tag to admit forward actions.
    loop.choice = dict(mode='takeover')
    api = agent.api
    api.tools = recovery_tools('A4',api.tools)
    last = perf_counter()

    def dispatch(name, args, call_id):
        nonlocal last
        t = loop.trace
        t.event('inference', job='recover', stage='execute', frame=t.frame, tool=name,
                elapsed=perf_counter()-last, thread=agent.thread)
        call = dict(tool=name, arguments=args, call_id=call_id, stage='execute')
        try:
            data, images = loop.dispatch(name,args)
        except (ValueError,KeyError,TypeError) as e:
            log(folder/'context.jsonl',error=str(e),**call)
            reply = dict(success=False, contentItems=[dict(type='inputText',text=str(e))])
        else:
            log(folder/'context.jsonl',result=data,images=[label for label,_ in images],**call)
            parts = [dict(type='inputText',text=compact(data))]
            for label,path in images:
                parts.extend([dict(type='inputText',text=label),
                              dict(type='inputImage',imageUrl=image_part(path)['image_url']['url'])])
            reply = dict(success=True, contentItems=parts)
            api.terminal = loop.result is not None
        last = perf_counter()
        return reply

    def correct(_):
        if loop.result is None:
            loop.trace.event('recovery_correction', stage='execute', frame=loop.trace.frame, required='stop')
            return 'Navigation is still active. Continue with the tools and use stop at the goal.'

    state = dict(review_verdict=loop.verdict,current_frame=loop.trace.frame,moves_left=loop.remaining)
    api.turn(agent.thread,[text_input(FULL),text_input(compact(state))],
             'execute',folder.parent,dispatch,correction=correct)
    if loop.result is None:
        # Keep the registered scorer's policy-failure enum. full_control.json disambiguates.
        raise CodexFailure('missing_handoff')
    agent.close()


class FullEpisode(ArmEpisode):
    """Run the frozen native prefix, then give the last leg (including STOP) to the VLM."""
    def _full_step(self, action):
        # Keep simulator exceptions outside the recoverable argument-error path.
        try:
            if action == 'stop':
                if self.world.done or self.trace.left < 1:
                    raise RuntimeError('No remaining STOP action.')
                self.world.step(ACTIONS.index(action))
                self.trace.observe(self.world.image(),'external',ACTIONS.index(action),None)
            else:
                self._commit('external',action,None)
                if self.world.done and self.trace.left:
                    raise RuntimeError('Premature termination in full control.')
        except Exception as exc:
            raise RuntimeError('Full-control action or observation failed') from exc

    def _decide(self, plan, reviews, locked):
        if locked['verdict']=='false_alarm':
            return super()._decide(plan,reviews,locked)
        self.session.close(recovery=True)
        self.session = None
        t, start, trigger = self.trace, perf_counter(), reviews[-1]
        folder = locked['folder']
        self.takeovers += 1
        self.monitor.boundary(t.frame,'takeover')
        t.event('takeover',frame=t.frame,original_proposal=plan)
        record = dict(version=self.version, effective_at=t.frame, observed_at=trigger['observed_at'],
                      decided_at=trigger['decided_at'], proposal=plan['proposal_id'], budget=t.left,
                      prefix=self._prefix(plan), alarm=folder.name, verdict=locked['verdict'],
                      discarded=plan['actions'],strategy='full_control',handoff_at=None,
                      next_actor='none',allow_external_stop=True,takeover_seconds=start-t.start)
        loop = FullLoop(locked['review'],t,self._full_step,verdict=locked['verdict'])
        try:
            full_stage(self.strong,loop,folder/'recovery')
        except CodexFailure as exc:
            if not exc.policy_failure:
                raise
            record['policy_failure'] = str(exc)
            self._finish_full(record,folder,loop,start,'missing_stop' if str(exc)=='missing_handoff' else str(exc))
            raise
        self._finish_full(record,folder,loop,start,loop.result['reason'])
        return None

    def _finish_full(self, record, folder, loop, start, reason):
        t = self.trace
        record.update(option='E' if loop.moves else 'C',moves=loop.moves,
                      control_seconds=perf_counter()-start,evidence_end=t.frame,terminal=reason)
        save(folder/'full_control.json',dict(reason=reason,frame=t.frame,moves=loop.moves,
                                             allow_external_stop=True))
        self.decisions.append(record)
        t.event('decision',**record)

    def run(self):
        # The frozen runtime requires a handback after each intervention. A4 ends
        # immediately after the first confirmed takeover, without synthesizing a handback.
        t, cfg = self.trace, self.cfg
        if cfg.mode != 'online':
            raise ValueError('Full control is only defined online')
        self.version = self.version.replace('codex_v3b_pool_', 'api_v3b_pool_', 1)
        self.world.reset()
        self.expert.env = self.world.env
        t.observe(self.world.image())
        reason = 'budget'
        try:
            self._monitor()
            self.session = self.expert.open(self.world.instruction, [], t)
            while t.left and not self.world.done:
                plan = self._predict(self.session,'native')
                reviews = self.monitor.check(plan)
                if reviews and self.takeovers < cfg.max_interventions:
                    plan = self._intervene(plan,reviews)
                    if plan is None:
                        reason = 'policy_failure' if self.policy_failure else self.decisions[-1]['terminal']
                        break
                action = plan['actions'][0]
                self._commit('expert',action,plan['proposal_id'])
                if action=='stop':
                    reason = plan['stop_source'] or 'native'
                    break
        finally:
            if self.session:
                self.session.close()
            if self.monitor:
                self.monitor.close()
        for i,row in enumerate(self.decisions):
            row['until'] = next((d['effective_at'] for d in self.decisions[i+1:] if d['option']!='A'),t.frame)
        score = self.world.score()
        if self.policy_failure:
            score.update(success=0,spl=0.,policy_failure=self.policy_failure)
        jobs = {}
        for job,elapsed in t.calls:
            info = jobs.setdefault(job,dict(count=0,seconds=0.))
            info['count'] += 1
            info['seconds'] += elapsed
        result = dict(**score,stop_reason=reason,expert=self.expert.name,mode=cfg.mode,
                      branch=None,version=self.version,seed=cfg.seed,budget=cfg.budget,
                      steps=t.frame,external_moves=self.external,takeovers=self.takeovers,
                      zero_move=sum(d['option']=='C' for d in self.decisions),probes=0,
                      native_calls=self.native_calls,model_calls=len(t.calls),job_costs=jobs,
                      seconds=perf_counter()-t.start,instruction=self.world.instruction,decisions=self.decisions)
        save(t.root/'result.json',result)
        return result


def install(arm):
    """Return isolated (episode, agent) classes for a single v004 client or C branch."""
    from routes import Agent, Thread
    if arm == 'V':
        return ApiEpisode, Agent
    if arm not in ARMS:
        raise ValueError('Unknown arm '+str(arm))

    class ControlThread(Thread):
        terminal = False

        def request(self):
            # No further HTTP request after a committed STOP or exhausted motion budget.
            if self.terminal:
                return []
            return super().request()

    class ArmAgent(Agent):
        reviewing = False

        def __init__(self, work, prompts, broker, lane):
            p = prompts_for(arm,prompts)
            if arm == 'A4':
                PromptAgent.__init__(self,ControlThread(p['base'],broker,lane),p)
            else:
                super().__init__(work,p,broker,lane)

        def review(self, review, trace):
            self.reviewing = True
            try:
                return super().review(review,trace)
            finally:
                self.reviewing = False

        def close(self):
            # B3 keeps the same review context when an otherwise valid veto is overridden.
            if arm == 'B3' and self.reviewing:
                return
            return super().close()

        def recover(self, loop, folder):
            if arm == 'A1':
                folder.mkdir()
                loop.choice = dict(mode='restart',frame=loop.trace.frame)
                loop.result = dict(strategy='restart',frame=loop.trace.frame,
                                   instruction=self.restart_instruction)
                self.handbacks.append(dict(pause_frame=loop.review.frame,handoff_frame=loop.trace.frame,
                                           mode='restart',instruction=self.restart_instruction))
                self.close()
                return
            if arm in ('A2','A3'):
                original = self.api.tools
                self.api.tools = recovery_tools(arm,original)
                try:
                    return super().recover(FixedChoice(loop,arm),folder)
                finally:
                    # New alarms must have exactly the same review interface as V.
                    self.api.tools = original
            return super().recover(loop,folder)

    class Episode(FullEpisode if arm == 'A4' else ArmEpisode):
        pass
    Episode.arm = arm
    return Episode, ArmAgent
