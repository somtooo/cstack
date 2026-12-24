"""Launch an explicitly selected reviewer and record a common conversation trace."""
import json
import re
import subprocess


READERS = {
    'opus': ('claude', 'claude-opus-5-6', 'medium'),
    'astra': ('codex', 'gpt-6.3-astra', 'medium'),
    'neon': ('agy', 'gemini-4-neon-high', 'high'),
}


def _reader(reader):
    if reader not in READERS:
        raise ValueError('select opus, astra or neon')
    return READERS[reader]


def check_model(reader):
    """Native CLIs report the selected model at run time if available."""
    cli, model, _ = _reader(reader)
    try:
        probe = subprocess.run([cli, 'models' if reader == 'neon' else '--version'],
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(f'cannot check {cli}: {error}') from error
    if probe.returncode:
        raise ValueError(f'{cli} check failed ({probe.returncode}): {probe.stderr.strip()[:300]}')
    if reader == 'neon' and not any(line.split()[:1] == [model] for line in probe.stdout.splitlines()):
        raise ValueError('Neon High unavailable')


def _command(reader, checkout, session):
    cli, model, effort = _reader(reader)
    if reader == 'astra':
        command = [cli, 'exec', '--skip-git-repo-check', '-s', 'workspace-write',
                   '--ignore-user-config', '--web-search', 'disabled', '--disable', 'multi_agent_v2',
                   '-m', model, '--effort', effort, '--json']
        command.extend(['resume', session] if session else ['--no-subagents', '--no-read-memories'])
        return [*command, '-']
    if reader == 'opus':
        blind = checkout.name.endswith('-naming') and not (checkout / 'source').exists()
        command = [cli, '-p', '--model', model, '--effort', effort, '--restricted',
                   '--safe-mode', '--permission-mode', 'acceptEdits', '--strict-mcp-config',
                   '--tools', 'Read,Edit,Write' if blind else 'Read,Edit,Write,Grep,Glob,Bash']
        if not blind:
            command.extend(['--allowedTools', 'Bash(git diff:*)', 'Bash(git show:*)',
                            'Bash(git status:*)', 'Bash(git grep:*)', 'Bash(git log:*)',
                            'Bash(rg:*)', 'Bash(sed -n:*)', 'Bash(cat:*)'])
        command.extend(['--output-format', 'stream-json', '--verbose'])
        if session:
            command.extend(['--resume', session])
        return command
    command = [cli, '--model', model, '--effort', effort, '--mode', 'auto',
               '--sandbox', '--output-format', 'stream-json']
    if session:
        command.extend(['--conversation', session])
    return command


def _session(value):
    # Both native resume commands also accept selectors. Never pass an option or path.
    if not isinstance(value, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*', value):
        raise ValueError('missing or invalid conversation ID')
    return value


def _validate(data, actual, model, effort):
    if not isinstance(data, dict):
        raise ValueError('invalid event metadata')
    for key in ('session_id', 'thread_id', 'conversation_id'):
        if data.get(key, actual) != actual:
            raise ValueError('changed conversation ID')
    if data.get('model', model) != model:
        raise ValueError(f'expected model {model}')
    for key in ('effort', 'reasoning_effort', 'model_reasoning_effort', 'effortLevel'):
        if data.get(key, effort) != effort:
            raise ValueError(f'expected {effort} effort')


def _normalize(reader, native, out, session, returncode, *, init_only=False):
    _, model, effort = _reader(reader)
    actual = None
    complete = False
    response = ''
    with native.open('rb') as stream:
        for line in stream:
            if not line.strip():
                continue
            event = json.loads(line)
            if not isinstance(event, dict) or complete:
                raise ValueError('invalid or trailing provider event')
            kind = event.get('event' if reader == 'neon' else 'type')
            if not isinstance(kind, str):
                raise ValueError('missing provider event type')
            if reader == 'opus':
                init = kind == 'system' and event.get('subtype') == 'init'
                identity = event.get('session_id')
                if actual is None and kind == 'system' and not init:
                    continue  # Claude can report startup hooks before init.
            elif reader == 'astra':
                init = kind == 'thread.started'
                identity = event.get('thread_id')
            else:
                init = kind == 'init'
                identity = event.get('conversation_id')

            if actual is None:
                if not init:
                    raise ValueError('missing conversation init')
                actual = _session(identity)
                if session is not None and session != actual:
                    stage = {'investigate': 'investigation', 'reconsider': 'design recheck'}
                    name = stage.get(native.name.split('.')[0], 'resumed')
                    raise ValueError(f'unexpected conversation: wrong {name} session')
            elif init:
                raise ValueError('duplicate conversation init')
            _validate(event, actual, model, effort)
            if init:
                _validate(event.get('init', {}), actual, model, effort)
                if reader == 'opus' and event.get('model') != model:
                    raise ValueError('missing Claude model')
                print(json.dumps(dict(event='init', conversation_id=actual, model=model,
                                      effort=effort, native=native.name)), file=out, flush=True)
                if init_only:
                    return actual
                continue

            if reader == 'astra':
                if 'turn' in event:
                    _validate(event['turn'], actual, model, effort)
                if kind in ('turn.failed', 'error'):
                    raise ValueError('Codex reported an error')
                if kind == 'item.completed':
                    item = event.get('item')
                    if not isinstance(item, dict):
                        raise ValueError('invalid Codex item')
                    if item.get('type') == 'agent_message':
                        response = item.get('text')
                complete = kind == 'turn.completed'
            elif reader == 'opus':
                if kind == 'assistant':
                    _validate(event.get('message'), actual, model, effort)
                if kind == 'result':
                    usage = event.get('modelUsage', {})
                    if not isinstance(usage, dict) or (usage and model not in usage):
                        raise ValueError(f'expected usage for {model}')
                    complete = (identity == actual and event.get('subtype') == 'success'
                                and not event.get('is_error'))
                    if not complete:
                        raise ValueError('failed or mismatched Claude result')
                    response = event.get('result', '')
            elif kind == 'result':
                result = event.get('result')
                _validate(result, actual, model, effort)
                complete = result.get('status') == 'SUCCESS' and result.get('conversation_id') == actual
                if not complete:
                    raise ValueError('failed or mismatched Neon result')
                response = result.get('response', '')
    if not complete or not isinstance(response, str):
        raise ValueError('incomplete provider trace')
    result = dict(status='ERROR' if returncode else 'SUCCESS', conversation_id=actual, response=response)
    print(json.dumps(dict(event='result', result=result)), file=out)


def invoke(reader, checkout, prompt, trace, session=None):
    """Return CompletedProcess. Retain raw evidence and never seal a failed turn as successful."""
    if session is not None:
        _session(session)
    command = _command(reader, checkout, session)
    native = trace.with_suffix('.native.jsonl')
    errors = trace.with_suffix('.stderr')
    with trace.open('x') as out, native.open('xb') as raw, errors.open('xb') as err, prompt.open('rb') as src:
        stdin = src
        if reader == 'neon':
            command.extend(['-p', src.read().decode()])
            stdin = subprocess.DEVNULL
        try:
            process = subprocess.run(['timeout', '-k', '30s', '30m', *command],
                                     cwd=checkout, stdin=stdin, stdout=raw, stderr=err)
        except KeyboardInterrupt:
            try:
                _normalize(reader, native, out, session, 130)
            except ValueError:
                pass
            raise
        try:
            _normalize(reader, native, out, session, process.returncode)
        except ValueError as error:
            if process.returncode and out.tell():
                # The launcher needs the init to resume an interrupted first reading.
                err.write(f'\n{reader}: {error}\n'.encode())
                return process
            raise ValueError(f'{reader} exited {process.returncode}: {error}; see {native} and {errors}') from error
        return process
