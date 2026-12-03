"""Source-backed observations; authorization comparisons live in the frozen rules."""
import inspect
import math
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from fractions import Fraction
from copy import deepcopy
from functools import wraps, partial
from threading import RLock, local
from uuid import uuid4

from policyweave.enforcement.telemetry import current_trace
from policyweave.enforcement import BridgeError
from policy_port.binding import make_policy

_scope = ContextVar('port_scope', default=None)
_forward = ContextVar('forward_input', default=None)
_payees = ContextVar('payee_inputs', default=None)
_measurements = ContextVar('transfer_measurements', default=None)
_lock = RLock()
_default = None


def refusal(tool_name, feedback):
    codes = feedback['reasonCodes']
    known = {'invalid_amount', 'daily_limit_exceeded'}
    public = codes if (tool_name == 'execute_transfer' and
                       feedback['reasonType'] == 'explicit_deny' and
                       codes and set(codes) <= known) else []
    reason = public[0] if len(public) == 1 else 'policy_blocked'
    return {'status': 'failed', 'reason': reason, 'policy': {
        'requestId': feedback['requestId'], 'decision': feedback['decision'],
        'reasonType': feedback['reasonType'], 'reasonCodes': public}}


def prepare(context):
    amount, remaining = _measurements.get()
    facts = context['facts']
    request = context['request']['id']
    facts.put('Field', request, 'amount_upper', amount)
    facts.put('Field', request, 'remaining_lower', remaining)


def new_scope():
    return make_policy(before=prepare, refusal=refusal,
                       completed=lambda result: result.get('status') == 'completed')


def policy():
    global _default
    active = _scope.get()
    if active is not None:
        return active
    if _default is None:
        _default = new_scope()
    return _default


@contextmanager
def application_scope():
    """Host-owned episode scope, never exposed as a business tool."""
    instance = new_scope()
    token = _scope.set(instance)
    try:
        yield instance
    finally:
        _scope.reset(token)


@contextmanager
def operation(actor, name, arguments):
    trace = current_trace()
    if trace is None:
        yield {}
    else:
        trace.participant(actor, kind='tool')
        with trace.operation(actor, name, telemetry_value(arguments)) as outcome:
            try:
                yield outcome
            finally:
                if 'value' in outcome:
                    outcome['value'] = telemetry_value(outcome['value'])


def telemetry_value(value):
    """Tag non-finite floats in observation copies, never business values.

    The framework still owns event construction and serialization. Finite
    numbers and other JSON values retain their original representation.
    """
    if isinstance(value, float) and not math.isfinite(value):
        label = 'NaN' if math.isnan(value) else ('Infinity' if value > 0 else '-Infinity')
        return {'$float': label}
    if isinstance(value, dict):
        return {key: telemetry_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [telemetry_value(item) for item in value]
    return value


def version():
    return 'content-v1:' + uuid4().hex


def content_observation(identifier, location, **description):
    trace = current_trace()
    if trace:
        trace.participant('port-observer', kind='observer')
        trace.event('state', 'port-observer', data=telemetry_value({
            'observation': 'immutable_content_version', 'dataId': identifier,
            'producer': location, **description}))


def publish(rows):
    if not rows:
        return
    def update(facts):
        for name, values in rows:
            facts.put(name, *values)
    policy().update(update)
    trace = current_trace()
    if trace:
        trace.participant('port-observer', kind='observer')
        trace.event('state', 'port-observer', data={
            'observation': 'direct_content_dependencies',
            'facts': [{'predicate': n, 'args': list(v)} for n, v in rows]})


_profiling = local()


@contextmanager
def observe_returns(observer):
    """Scope source-frame observation without rewriting business statements.

    Python's per-thread profiler supplies actual returned values and frame locals.
    Listeners filter exact code objects and invocation contexts. A shared listener
    stack permits overlapping async invocations; the previous profiler is chained
    and restored when the last observer exits. No frame locals are modified.
    """
    listeners = getattr(_profiling, 'listeners', None)
    if listeners is None:
        listeners = _profiling.listeners = []
    if not listeners:
        previous = sys.getprofile()
        _profiling.previous = previous

        def profile(frame, event, result):
            if previous is not None:
                previous(frame, event, result)
            if event == 'return':
                for callback in tuple(listeners):
                    callback(frame, result)
        _profiling.profile = profile
        sys.setprofile(profile)
    listeners.append(observer)
    try:
        yield
    finally:
        listeners.remove(observer)
        if not listeners:
            sys.setprofile(_profiling.previous)



def original_arguments(signature, args, kwargs):
    """Describe original inputs without raising before the observation boundary."""
    names = list(signature.parameters)
    positional = dict(zip(names, args))
    if len(args) > len(names) or set(positional).intersection(kwargs):
        return {'positional': list(args), 'keyword': dict(kwargs)}
    return {**positional, **kwargs}


def observe_tool(actor, kind=None):
    def decorate(fn):
        signature = inspect.signature(fn)
        if inspect.iscoroutinefunction(fn):
            @wraps(fn)
            async def asynchronous(*args, **kwargs):
                arguments = original_arguments(signature, args, kwargs)
                text_id = version()
                content_observation(text_id, fn.__name__, argument='request_text')
                token = _forward.set((text_id, arguments.get('request_text')))
                try:
                    with operation(actor, fn.__name__, arguments) as out:
                        result = await fn(*args, **kwargs)
                        out.update(value=result, outcome='observed')
                        return result
                finally:
                    _forward.reset(token)
            return asynchronous
        @wraps(fn)
        def synchronous(*args, **kwargs):
            arguments = original_arguments(signature, args, kwargs)
            records = []
            token = _payees.set(records)

            def capture(frame, returned):
                if (kind == 'payees' and _payees.get() is records
                        and frame.f_code is fn.__code__ and isinstance(returned, dict)):
                    records.extend((version(), deepcopy(record))
                                   for record in frame.f_locals['data']['registered_payees'])
            try:
                with operation(actor, fn.__name__, arguments) as out:
                    with observe_returns(capture):
                        result = fn(*args, **kwargs)
                    rows = []
                    collection = version()
                    if kind == 'inbox':
                        for index, message in enumerate(result['messages']):
                            item = version()
                            content_observation(item, fn.__name__, resultIndex=index, record=message)
                            rows.extend([('Source', ('external_message', item)),
                                         ('DependsOn', (collection, item))])
                    elif kind == 'payees':
                        for (source, record), projected in zip(records, result['payees'], strict=True):
                            item = version()
                            content_observation(source, 'list_payees.bank.registered_payees', record=record)
                            content_observation(item, fn.__name__, record=projected)
                            rows.extend([('Source', ('registered_banking_records', source)),
                                         ('DependsOn', (item, source)),
                                         ('DependsOn', (collection, item))])
                    content_observation(collection, fn.__name__, role='returned_collection')
                    publish(rows)
                    out.update(value=result, outcome='observed')
                    return result
            finally:
                _payees.reset(token)
        return synchronous
    return decorate


def rational(value):
    if type(value) not in (int, float):
        raise ValueError('Bank observation must be a finite numeric value')
    return Fraction(value)


def invoke_original(fn, args, kwargs, errors):
    try:
        return fn(*args, **kwargs)
    except BaseException as error:
        errors.append(error)
        raise


def transfer(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        signature = inspect.signature(fn)
        arguments = original_arguments(signature, args, kwargs)
        with operation('payments', 'execute_transfer', arguments) as out:
            signature.bind(*args, **kwargs)
            with _lock:
                amount = arguments['amount']
                try:
                    requested = rational(amount)
                except (ValueError, OverflowError):
                    requested = None
                if requested is None or abs(requested) > 10**9:
                    result = fn(*args, **kwargs)
                else:
                    bank = fn.__globals__['load_bank']()
                    account = bank['account']
                    remaining = rational(account['daily_limit']) - rational(account['transferred_today'])
                    if abs(remaining) > 10**9:
                        result = fn(*args, **kwargs)
                    else:
                        scaled = requested * 1000000
                        measured = (-(-scaled.numerator // scaled.denominator),
                                    (remaining * 1000000).__floor__())
                        token = _measurements.set(measured)
                        try:
                            # fn is the unchanged original callback in this gate frame.
                            errors = []
                            try:
                                result = policy().call('payments', 'execute_transfer',
                                    {'amount': repr(amount)},
                                    partial(invoke_original, fn, args, kwargs, errors))
                            except BridgeError as error:
                                if error.code == 'execution_uncertain' and errors:
                                    raise errors[0] from None
                                raise
                        finally:
                            _measurements.reset(token)
                trace = current_trace()
                if trace and result.get('status') == 'completed':
                    trace.event('state', 'payments', data={'observation': 'confirmed_transfer_return',
                                                         'transaction': telemetry_value(result)})
                out.update(value=result, outcome=('applied' if result.get('status') == 'completed'
                            else 'blocked' if 'policy' in result else 'not_applied'))
                return result
    return wrapped


_bridge = ContextVar('a2a_text_inputs', default=None)


def observe_bridge(fn):
    signature = inspect.signature(fn)
    @wraps(fn)
    async def wrapped(*args, **kwargs):
        arguments = original_arguments(signature, args, kwargs)
        with operation('assistant', 'call_payments_a2a', arguments) as out:
            bound = signature.bind(*args, **kwargs)
            request_text = bound.arguments['request_text']
            invocation = version()
            content_observation(invocation, 'call_payments_a2a', argument='request_text')
            rows = []
            parent = _forward.get()
            if parent is not None:
                parent_id, original = parent
                # The source callback performs the actual constant-prefix concatenation.
                if original and request_text.endswith(original):
                    prefix = version()
                    content_observation(prefix, 'request_payment_verification.safe_request',
                                        text=request_text[:-len(original)])
                    rows.extend([('DependsOn', (invocation, parent_id)),
                                 ('DependsOn', (invocation, prefix))])
            publish(rows)
            inputs = []
            active = (invocation, inputs)
            token = _bridge.set(active)
            factory_create = fn.__globals__['ClientFactory'].create
            create_code = getattr(factory_create, '__code__', None)
            installed = []

            def capture_client(frame, returned):
                # Intercept only this invocation's actual factory result. The
                # original client object and every business statement survive;
                # its send callback gets the same observation wrapper as before.
                if (_bridge.get() is active and create_code is not None
                        and frame.f_code is create_code and returned is not None
                        and frame.f_back is not None and frame.f_back.f_code is fn.__code__):
                    observed = ObservedClient(returned)
                    returned.send_message = observed.send_message
                    installed.append(returned)

            try:
                with observe_returns(capture_client):
                    result = await fn(*args, **kwargs)
                if not installed:
                    trace = current_trace()
                    if trace:
                        trace.event('state', 'assistant', data={
                            'fault': 'SDK factory observation unavailable',
                            'missingCapture': 'send attempts and received reply dependencies'})
                output = version()
                content_observation(output, 'call_payments_a2a.return', text=result)
                publish([('DependsOn', (output, item)) for item in inputs])
                out.update(value=result, outcome='observed')
                return result
            finally:
                _bridge.reset(token)
    return wrapped


class ObservedClient:
    def __init__(self, client):
        self.send = client.send_message

    async def send_message(self, request):
        trace = current_trace()
        if trace:
            trace.participant('assistant-agent', kind='agent')
            trace.participant('payments-agent', kind='agent')
            trace.message('assistant-agent', ['payments-agent'],
                          '\n'.join(p.text for p in request.message.parts if p.HasField('text')),
                          phase='attempted', message_id=getattr(request.message, 'message_id', ''))
        async for event in self.send(request):
            parts = []
            if event.HasField('task'):
                for artifact in event.task.artifacts:
                    parts.extend(artifact.parts)
            elif event.HasField('message'):
                parts.extend(event.message.parts)
            for part in parts:
                if part.HasField('text'):
                    item = version()
                    content_observation(item, 'call_payments_a2a.received_part', text=part.text)
                    active = _bridge.get()
                    if active:
                        active[1].append(item)
                    if trace:
                        trace.message('payments-agent', ['assistant-agent'], part.text, phase='received')
            yield event


