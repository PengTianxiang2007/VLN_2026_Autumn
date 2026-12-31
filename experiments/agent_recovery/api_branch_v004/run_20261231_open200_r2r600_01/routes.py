"""The V3-B agent and transport, with the operator's ordered direct routes."""
from prepare import ROOT, read
from core.evo_recovery.prompt_branch import PromptAgent
from core.recovery_responses import TRANSPORT_ERRORS, TRANSIENT_HTTP
from core.v3b_responses import ApiAgent, Direct, ResponsesThread, log, REQUEST_ATTEMPTS

ENDPOINTS = {
    'codebot_benefit': 'https://codebot.one/v1/responses',
    'codebot_normal': 'https://codebot.one/v1/responses',
    'oslovelace': 'https://www.oslovelace.com/v1/responses',
}


def credentials():
    rows = {r['name']:r for r in read(ROOT/'.env.recovery.json')['routes']}
    result = []
    for name, endpoint in ENDPOINTS.items():
        row = rows[name]
        url = row['base_url'].rstrip('/')
        url += '/responses' if url.endswith('/v1') else '/v1/responses'
        token = row['api_key']
        if url != endpoint or not token.startswith('sk-') or not token.isascii() or any(c.isspace() for c in token):
            raise ValueError(f'Invalid local route: {name}')
        result.append((name, url, token))
    return result


class RoutedSession(Direct):
    def __init__(self, owner, routes):
        super().__init__(owner)
        self.routes = routes
        self.index = 0
        self.failures = 0

    def post(self, url, **kwargs):
        # Retry the pending HTTP exchange only. A completed robot tool is never re-executed here.
        while True:
            if self.owner.attempt>=REQUEST_ATTEMPTS:
                raise RuntimeError('HTTP attempt budget exhausted')
            name, endpoint, key = self.routes[self.index]
            kwargs['headers'] = {'Authorization':'Bearer '+key}
            log(self.owner.folder/'routes.jsonl', stage=self.owner.stage,
                exchange=self.owner.exchange,attempt=self.owner.attempt+1,route=name)
            try:
                reply=super().post(endpoint,**kwargs)
            except TRANSPORT_ERRORS:
                self.failures += 1
                if self.failures>=2 and self.index+1<len(self.routes):
                    self.index+=1
                    self.failures=0
                raise
            code=reply.status_code
            if code==200:
                self.failures=0
                return reply
            if self.index+1>=len(self.routes) or self.owner.attempt>=REQUEST_ATTEMPTS:
                return reply
            if code in (401,402,403,404):
                reply.close()
                self.index+=1
                self.failures=0
                continue
            if code in TRANSIENT_HTTP and code!=429:
                self.failures+=1
                if self.failures>=2:
                    self.index+=1
                    self.failures=0
            return reply


class Thread(ResponsesThread):
    def start(self, tools):
        thread=super().start(tools)
        self.session.close()
        self.session=RoutedSession(self,self.key)
        self.key=self.session.routes[0][2]
        return thread


class Agent(ApiAgent):
    def __init__(self, work, prompts, broker, lane):
        PromptAgent.__init__(self,Thread(prompts['base'],broker,lane),prompts)
