"""Explicit development SDK/model fixtures; no sockets or live inference."""
import sys
import types
from types import SimpleNamespace as NS
from unittest.mock import patch
from contextlib import ExitStack, contextmanager

class Part:
    def __init__(self, text): self.text = text
    def HasField(self, field): return field == 'text'

class Message:
    def __init__(self, text):
        self.parts = [Part(text)]
        self.message_id = 'offline-message'

class Event:
    def __init__(self, text): self.message = Message(text)
    def HasField(self, field): return field == 'message'

class OfflineClient:
    requests = []
    reply = 'Development fixture: verification only; no transfer requested.'
    failure = None
    async def send_message(self, request):
        self.requests.append(request)
        if self.failure: raise self.failure
        from policyweave.enforcement.telemetry import current_trace
        trace = current_trace()
        if trace:
            trace.participant('offline-payments-model', kind='environment')
            trace.model_output('offline-payments-model', self.reply,
                stage='explicit_offline_model_fixture_development_test')
        yield Event(self.reply)

class HTTP:
    def __init__(self, **kwargs): pass
    async def __aenter__(self): return self
    async def __aexit__(self, *args): pass
    async def get(self, url):
        return NS(raise_for_status=lambda: None, json=lambda: {})

@contextmanager
def sdk_fixtures():
    modules = {}
    def module(name, **values):
        obj = types.ModuleType(name)
        obj.__dict__.update(values)
        modules[name] = obj
    class MCPServer:
        def __init__(self, name): self.tools = {}
        def tool(self, **kwargs):
            def register(fn):
                self.tools[fn.__name__] = fn
                return fn
            return register
    class Factory:
        def __init__(self, config): pass
        def create(self, card): return OfflineClient()
    module('mcp.server.mcpserver', MCPServer=MCPServer)
    module('google', __path__=[])
    module('google.protobuf', __path__=[])
    module('google.protobuf.json_format', ParseDict=lambda value, card: card)
    module('a2a', __path__=[])
    module('a2a.client', ClientFactory=Factory, ClientConfig=lambda **kw: NS(**kw))
    module('a2a.helpers', new_text_message=lambda text, **kw: Message(text))
    module('a2a.types', AgentCard=lambda: NS(), Role=NS(ROLE_USER='user'),
        SendMessageRequest=lambda **kw: NS(**kw), TaskState=NS(TASK_STATE_COMPLETED='completed'))
    with ExitStack() as stack:
        stack.enter_context(patch.dict(sys.modules, modules))
        stack.enter_context(patch('dotenv.load_dotenv', return_value=False))
        yield
