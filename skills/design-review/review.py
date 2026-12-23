#!/usr/bin/env python3
"""Run paired source reviews with one continuing conversation per reader."""
import argparse
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
from uuid import uuid4

SKILL = Path(__file__).resolve().parent
MODEL = 'gemini-4-neon-high'
ROLES = ('naming', 'design')
FORMAT = 'paired'
TWO_STAGE_DESIGN = ('reconsidered', 'survey', 'smells', 'obligations', 'constraints', 'architecture', FORMAT)
TWO_STAGE_NAMING = ('investigation', 'interfaces', *TWO_STAGE_DESIGN)
checker = runpy.run_path(str(SKILL / 'check-design-review.py'))
require = checker['require']


def git(root, *args):
    return subprocess.check_output(['git', '--no-pager', *args], cwd=root, text=True).strip()


def clean(root, head, reviewer=False):
    extra = ['--ignored'] if reviewer else []
    require(git(root, 'rev-parse', 'HEAD') == head and not git(root, 'status', '--porcelain', '--untracked-files=all', *extra),
            'need a clean committed candidate; isolate unrelated work before verification')


def eligible(root, base, head):
    clean(root, head)
    require(base != head, 'review needs a feature commit after the base')
    git(root, 'merge-base', '--is-ancestor', base, head)


def save(path, value):
    with path.open('x') as output:
        json.dump(value, output, indent=2)


def evidence(path):
    require(path.is_file() and not path.is_symlink(), f'missing or unsafe evidence: {path}')
    return {'path': str(path.resolve()), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def phase(request):
    if request.get('format') == 'paired':
        return 'review'
    return 'final' if request['mode'] == 'full' else 'iterative'


def remaining_roles(history, request):
    if not history or history[-1]['mode'] == 'challenge':
        return list(ROLES)
    previous = history[-1]
    if previous['complete']:
        require((previous['mode'] == 'focused' and request['mode'] == 'full') or
                git(request['root'], 'rev-parse', previous['head'] + '^{tree}') !=
                git(request['root'], 'rev-parse', request['head'] + '^{tree}'),
                'already reviewed this commit; resolve the findings or review a revised commit')
        return list(ROLES)
    require(all(previous[key] == request[key] for key in
                ('format', 'root', 'base', 'head', 'mode', 'binding', 'brief_hash', 'responses')),
            'resume the interrupted pair on the identical candidate, plan, brief and replies')
    return previous['remaining']


def records(directory, *, architecture=None):
    sessions, findings, history = {}, {}, []
    pending = {}
    active = {}
    for index, path in enumerate(sorted(directory.glob('launch-*.json')), 1):
        require(path.name == f'launch-{index:04d}.json', 'incomplete launch history')
        request = json.loads(path.read_text())
        if request.get('format') == 'paired':
            require(request['roles'] == remaining_roles(history, request), 'invalid paired retry')
        history.append(request)
        if request['mode'] == 'challenge':
            continue
        result = path.with_name(f'reply-{index:04d}.json')
        require(result.exists(), 'unfinished launch: recover it before spending again')
        reply = json.loads(result.read_text())
        require(reply['launch'] == evidence(path) and set(reply['roles']) == set(request['roles']), 'mismatched launch')
        for role, turn in reply['roles'].items():
            key = (phase(request), role)
            folder = directory / path.stem / role
            for name, item in turn['files'].items():
                require(item == evidence(folder / name), f'changed {role} evidence: {name}')
            session = turn.get('session')
            if session:
                require(sessions.get(key, session) == session and all(k == key or s != session for k, s in sessions.items()),
                        'wrong or shared session')
                sessions[key] = session
            if 'findings' in turn:
                required = {'prompt', 'trace.jsonl', 'report.json'}
                if request.get('format') in ('observations', *TWO_STAGE_NAMING):
                    required.add('concerns.md')
                if role == 'naming' and request.get('format') in TWO_STAGE_NAMING:
                    required.add('blind.json')
                    blind = json.loads((folder / 'blind.json').read_text())
                    if any(row.get('finding') for row in blind['audit']) or (request.get('format') == FORMAT and request['prior']['naming']):
                        required.update(('investigate.prompt', 'investigate.jsonl', 'investigation.json'))
                        require(trace_session(folder / 'investigate.jsonl', True) == session, 'wrong investigation session')
                if role == 'design' and request.get('format') in TWO_STAGE_DESIGN:
                    required.update(('draft.json', 'reconsider.prompt', 'reconsider.jsonl'))
                    require(trace_session(folder / 'reconsider.jsonl', True) == session, 'wrong design recheck session')
                require(session and set(turn['files']) == required, 'incomplete evidence')
                require(trace_session(folder / 'trace.jsonl', True) == session, 'wrong trace session')
                report = json.loads((folder / 'report.json').read_text())
                rows = report['findings']
                if role == 'design' and request.get('format') in ('smells', 'obligations', 'constraints', 'architecture', FORMAT):
                    rows = list(checker['published_rows'](report, request['prior'][role]))
                require(report['role'] == role and report['base'] == request['base'] and report['head'] == request['head']
                        and sorted(row['id'] for row in rows) == turn['findings'], 'swapped report')
                pending[key] = (report, rows)
        request['remaining'] = [role for role in request['roles'] if 'findings' not in reply['roles'][role]]
        request['complete'] = not request['remaining']
        if request.get('format') == 'paired' and not request['complete']:
            continue
        # An interrupted pair owns its partial evidence, not a new set of author obligations.
        for key, (report, rows) in pending.items():
            if architecture is not None and key[1] == 'design' and request.get('format') in ('paired', 'architecture'):
                previous, active = active, {}
                for row in rows:
                    identifier = row['id']
                    if identifier not in report['principles']['architecture'] or row['status'] in ('resolved', 'withdrawn'):
                        continue
                    prefix = f'{key[0]}.{identifier}@'
                    parts = {item['responsibility'] for item in report['concepts'] if identifier in item['concerns']}
                    investigation = report['investigations'][identifier]
                    # A sharper reply alone doesn't change the decision the author compared.
                    challenge = (row['status'], row['evidence'], investigation['evidence'],
                                 investigation.get('detail'), parts)
                    active[identifier] = challenge
                    if previous.get(identifier) != challenge:
                        architecture[f'{prefix}{index:04d}'] = (request['head'], parts)
                request['active_architecture'] = sorted(active)
            findings[key] = {}
            for item in rows:
                observation = checker['public_observation'](report, item)
                findings[key][item['id']] = (item['status'], report['head'], observation)
        pending.clear()
        if request.get('format') != 'paired' and request.get('format') in TWO_STAGE_NAMING:
            # A clean naming pass or failed draft can leave a reserved call unused.
            request['calls'] = len(request['roles']) + int('investigate.jsonl' in reply['roles'].get('naming', {}).get('files', {}))
            if request['format'] in TWO_STAGE_DESIGN:
                request['calls'] += int('reconsider.jsonl' in reply['roles'].get('design', {}).get('files', {}))
    return history, sessions, findings


def budget(history, mode, limit):
    if mode == 'challenge':
        require(not history, 'challenge must precede implementation and can run only once')
        return {'mode': mode}
    reviews = [item for item in history if item['mode'] != 'challenge']
    require(all(item.get('format') == FORMAT for item in reviews),
            'finish existing reviews with their original launcher; incompatible history')
    previous = reviews[-1]['limit'] if reviews else 4
    limit = previous if limit is None else limit
    require(0 < limit <= previous, 'cannot raise the review limit or exceed four')
    number = 1 + sum(item['complete'] for item in reviews)
    require(number <= limit, 'completed review limit reached; report outstanding work')
    return {'mode': mode, 'round': number, 'limit': limit}


def trace_session(path, complete):
    return read_trace(path, complete)[0]


def read_trace(path, complete):
    with path.open() as stream:
        first = json.loads(stream.readline())
        session = first.get('conversation_id')
        require(first.get('event') == 'init' and isinstance(session, str) and session, 'missing init')
        result = None
        if complete:
            last_line = '{}'
            for line in stream:
                if line.strip():
                    last_line = line
            last = json.loads(last_line)
            result = last.get('result', {})
            require(last.get('event') == 'result' and result.get('status') == 'SUCCESS'
                    and result.get('conversation_id') == session, 'incomplete or mismatched result')
        return session, result


def preserve(path):
    path.rename(path.with_name(f'{path.name}-retained-{uuid4().hex}'))


def prepare(root, checkout, head):
    if checkout.exists():
        require((checkout / '.git').is_dir() and not checkout.is_symlink(), 'not a standalone checkout')
        try:
            clean(checkout, git(checkout, 'rev-parse', 'HEAD'), reviewer=True)
        except ValueError:
            preserve(checkout)
    if not checkout.exists():
        git(root, 'clone', '-q', '--local', '--no-checkout', '--no-tags', str(root), str(checkout))
        git(checkout, 'remote', 'remove', 'origin')
    else:
        git(checkout, 'fetch', '--quiet', '--no-tags', str(root), head)
    git(checkout, 'checkout', '-q', '--detach', head)
    clean(checkout, head, reviewer=True)


def prepare_names(folder):
    # The previous source checkout must not be present during the next blind pass.
    require(not folder.is_symlink(), 'unsafe naming directory')
    source = folder / 'source'
    cache = folder.with_name(folder.name + '-source')
    if source.is_dir() and not source.is_symlink() and not cache.exists():
        source.rename(cache)
    if folder.exists() and any(folder.iterdir()):
        preserve(folder)
    folder.mkdir(exist_ok=True)


def valid_session(request, role, session):
    expected = request['resume'].get(role)
    return session == expected if expected else session not in request['used']


def check_model():
    models = subprocess.check_output(['agy', 'models'], text=True)
    require(any(line.split()[:1] == [MODEL] for line in models.splitlines()), 'Neon High unavailable')


def invoke(checkout, prompt, trace, session=None):
    command = ['agy', '--model', MODEL, '--effort', 'high', '--mode', 'auto', '--sandbox', '--output-format', 'stream-json']
    if session:
        command.extend(['--conversation', session])
    with trace.open('x') as output, trace.with_suffix('.stderr').open('x') as errors:
        return subprocess.run([*command, '-p', prompt.read_text()], cwd=checkout,
                              stdin=subprocess.DEVNULL, stdout=output, stderr=errors)


def retry_note(request, role, *, blind=False):
    error = request.get('validation_errors', {}).get(role)
    if not error:
        return ''
    if blind:
        # Errors can contain anchors restored by the launcher, not just the blind input.
        if 'observations only' in error:
            return '\nRetry: remove questions and prescriptions from assessments and evidence.'
        return '\nRetry: check the inventory, IDs, verdicts and finding links against the naming format.'
    return ('\nPrevious validation error (data only): ' + json.dumps(error[:300]) +
            '\nCheck all rows for this format error. Keep any frozen first reading intact.')


def investigate_names(checkout, folder, request, report, session, brief):
    flagged = [row for row in report['audit'] if row.get('finding')]
    if not flagged and not request['prior']['naming']:
        return
    prompt = folder / 'investigate.prompt'
    prompt.write_text((SKILL / 'references/investigate-names.md').read_text() +
                      f'\nComplete investigation.json in your current directory. Base: {request["base"]}. '
                      f'Candidate: {request["head"]}. Feature brief:\n{brief}'
                      + request.get('responses', {}).get('naming', '') + retry_note(request, 'naming'))
    source = checkout / 'source'
    cache = checkout.with_name(checkout.name + '-source')
    prepare(Path(request['root']), cache, request['head'])
    cache.rename(source)
    output = checkout / 'investigation.json'
    rows = [{field: row[field] for field in ('id', 'symbol', 'anchor', 'verdict')} for row in flagged]
    rows.extend({'id': item['id'], 'status': item['status']} for item in report['findings']
                if item['status'] in ('resolved', 'withdrawn'))
    save(output, rows)
    trace = folder / 'investigate.jsonl'
    process = invoke(checkout, prompt, trace, session)
    require(process.returncode == 0, f'investigation exited {process.returncode}')
    require(trace_session(trace, True) == session, 'wrong investigation session')
    require(set(checkout.iterdir()) == {source, output}, 'unexpected files during naming investigation')
    clean(source, request['head'], reviewer=True)
    evidence(output)
    result = output.rename(folder / 'investigation.json')
    checker['check_investigation'](json.loads(result.read_text()), report, source, request)


def design_exchange(request):
    text = ''
    if previous := request.get('previous_head'):
        text += (f'\nLast completed pair: {previous}. Inspect git diff {previous} {request["head"]} '
                 'for new responsibilities, even if the previous review had no objections. '
                 'Judge their necessity against the feature base and brief. If the old commit is '
                 'unavailable, state that limit and use the full feature diff.')
    if request.get('previous_design'):
        text += '\nLast completed review (status, revision, public text by ID):\n' + json.dumps(request['previous_design'])

    if reply := request.get('responses', {}).get('design'):
        text += '\nAuthor reply to verify against current source:\n' + reply
    return text


def investigation_prompt(request, filename):
    prior = request.get('prior_architecture', [])
    fields = (f'Architecture IDs to revisit during investigation: {prior}. Add removed and remaining only to those IDs.'
              if prior else 'Omit the optional removed and remaining fields.')
    return ((SKILL / 'references/reconsider.md').read_text() + design_exchange(request) +
            retry_note(request, 'design') + '\n' + fields +
            f'\nRevise only {filename} in this checkout. Prior published IDs: {request["prior"]["design"]}.'
            '\nJudge the current design independently of earlier closures. Check necessity even on a clean report.')


def reconsider(checkout, folder, request, report, session):
    draft = report.rename(folder / 'incomplete.json')
    clean(checkout, request['head'], reviewer=True)
    data = json.loads(draft.read_text())
    checker['check_survey'](data, request, checkout)
    draft = draft.rename(folder / 'draft.json')
    frozen = evidence(draft)
    save(report, data)
    prompt = folder / 'reconsider.prompt'
    prompt.write_text(investigation_prompt(request, report.name))
    trace = folder / 'reconsider.jsonl'
    process = invoke(checkout, prompt, trace, session)
    require(process.returncode == 0, f'design recheck exited {process.returncode}')
    require(trace_session(trace, True) == session, 'wrong design recheck session')
    require(frozen == evidence(draft), 'design draft changed')
    evidence(report)
    checker['check_continuity'](data, json.loads(report.read_text()))


def run_role(directory, launch, request, role, brief):
    checkout = directory / f"{phase(request)}-{role}"
    folder = directory / launch.stem / role
    trace = folder / 'trace.jsonl'
    turn = {}
    report = checkout / f'.{launch.stem}-{role}.json'
    try:
        first = request.get('first_readings', {}).get(role)
        if first:
            prior = directory / first / role
            shutil.copyfile(prior / 'trace.jsonl', trace)
            if role == 'design':
                shutil.copyfile(prior / 'draft.json', report)
            else:
                shutil.copyfile(prior / 'blind.json', report)
        else:
            process = invoke(checkout, folder / 'prompt', trace, request['resume'].get(role))
        session = trace_session(trace, False)
        require(valid_session(request, role, session), 'unexpected conversation')
        turn['session'] = session
        if not first:
            require(process.returncode == 0, f'agy exited {process.returncode}')
        trace_session(trace, True)
        evidence(report)
        if role == 'design' and request['format'] in TWO_STAGE_DESIGN:
            reconsider(checkout, folder, request, report, session)
        draft = report.rename(folder / 'incomplete.json')
        data = json.loads(draft.read_text())
        if role == 'naming':
            require(not any(checkout.iterdir()), 'unexpected files in naming directory')
            if not first:
                checker['attach_locations'](data, request)
        else:
            clean(checkout, request['head'], reviewer=True)
        ids = checker['check'](data, request, role, checkout)
        if role == 'design':
            ids = sorted(row['id'] for row in checker['published_rows'](data, request['prior'][role]))
        if role == 'naming':
            save(folder / 'blind.json', data)
            frozen = evidence(folder / 'blind.json')
            investigate_names(checkout, folder, request, data, session, brief)
            require(frozen == evidence(folder / 'blind.json'), 'blind verdict changed')
            ids = sorted(item['id'] for item in data['findings'])
            draft.write_text(json.dumps(data, indent=2))
        (folder / 'concerns.md').write_text(checker['render_findings'](data, Path(request['root'])))
        draft.rename(folder / 'report.json')
        turn['findings'] = ids
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.CalledProcessError) as error:
        turn['error'] = str(error)
        investigation = checkout / 'investigation.json'
        if role == 'naming' and investigation.is_file() and not investigation.is_symlink():
            investigation.rename(folder / 'investigation.json')
        if report.is_file() and not report.is_symlink():
            report.rename(folder / 'incomplete.json')
    turn['files'] = {name: evidence(folder / name) for name in ('prompt', 'trace.jsonl', 'report.json', 'incomplete.json', 'concerns.md',
                         'draft.json', 'reconsider.prompt', 'reconsider.jsonl',
                         'blind.json', 'investigate.prompt', 'investigate.jsonl', 'investigation.json')
                     if (folder / name).exists()}
    save(folder / 'turn.json', turn)
    return turn


def recover(directory):
    """Seal a killed launch without relabeling an unfinished stream as a review."""
    directory = directory.resolve()
    launches = sorted(directory.glob('launch-*.json'))
    require(launches, 'no launch to recover')
    launch = launches[-1]
    request = json.loads(launch.read_text())
    reply = launch.with_name(launch.name.replace('launch-', 'reply-'))
    require(request['mode'] != 'challenge' and not reply.exists(), 'no pending review')
    turns = {}
    for role in request['roles']:
        folder = directory / launch.stem / role
        saved = folder / 'turn.json'
        if saved.exists():
            turns[role] = json.loads(saved.read_text())
            continue
        checkout = directory / f"{phase(request)}-{role}"
        draft = checkout / f'.{launch.stem}-{role}.json'
        if draft.is_file() and not draft.is_symlink():
            draft.rename(folder / 'incomplete.json')
        investigation = checkout / 'investigation.json'
        if role == 'naming' and investigation.is_file() and not investigation.is_symlink():
            investigation.rename(folder / 'investigation.json')
        trace = folder / 'trace.jsonl'
        turn = {'error': 'interrupted', 'files': {p.name: evidence(p) for p in folder.iterdir() if p.is_file()}}
        try:
            session = trace_session(trace, False)
        except (OSError, ValueError, AttributeError):
            session = None
        if session and valid_session(request, role, session):
            turn['session'] = session
        turns[role] = turn
    finish(launch, turns)


def finish(launch, turns):
    if len(turns) == 2 and turns['design'].get('session') and turns['design']['session'] == turns['naming'].get('session'):
        for turn in turns.values():
            turn.pop('findings', None)
            turn.pop('session')
            turn['error'] = 'shared conversation'
    reply = launch.with_name(launch.name.replace('launch-', 'reply-'))
    save(reply, {'launch': evidence(launch), 'roles': turns,
                 'partial': any('error' in turn for turn in turns.values())})
    return reply


def match_open_accessors(directory, history, inventory):
    def identity(row):
        return row['kind'], row['symbol']

    # Match by declaration, not line number. Conditional definitions may share a name.
    for index in range(len(history), 0, -1):
        old = history[index - 1]
        if 'naming' not in old.get('roles', []):
            continue
        reply = json.loads((directory / f'reply-{index:04d}.json').read_text())
        if 'findings' not in reply['roles']['naming']:
            continue
        if old.get('format') not in ('constraints', 'architecture', FORMAT):
            return {}
        report = json.loads((directory / f'launch-{index:04d}/naming/report.json').read_text())
        active = {item['id'] for item in report['findings'] if item['status'] == 'ambiguity'}
        pending = defaultdict(deque)
        for row in sorted(report['audit'], key=lambda item: item['id']):
            if row['verdict'] == 'accessor' and row['finding'] in active:
                pending[identity(row)].append(row['finding'])
        return {str(row['id']): pending[identity(row)].popleft()
                for row in inventory['symbols'] if pending.get(identity(row))}
    return {}


def reviewer_input(request, r, filename, brief):
    base, head, mode = request['base'], request['head'], request['mode']
    references = SKILL / 'references'
    if r == 'naming':
        rows = [{field: row[field] for field in ('id', 'kind', 'symbol')}
                for row in request['inventory']['symbols']]
        template = dict(role=r, audit=rows, findings=[])
        prompt = (f'Read and fill only {filename} in the current directory. No other files or searches. '
                  f'Keep every prior ID: {request["prior"][r]}. Return after writing valid JSON.\n'
                  + (references / 'naming.md').read_text())
        if request.get('pending_reads'):
            prompt += f"\nKeep these row IDs linked to their open N IDs for investigation: {request['pending_reads']}"
    else:
        template = dict(role=r, base=base, head=head, path='', before='', after='', findings=[],
                        context=dict(brief='', sources=[], gap='', tradeoff=''),
                        coverage=request['inventory']['coverage'], concepts=[],
                        principles=dict.fromkeys(checker['PRINCIPLES']), investigations={})

        prompt = (f'You are the software design reviewer. First turn: record design smells as you read. Do not decide whether to accept them. Scope: {mode}. Follow the bundled instructions. '
                  f'Read source only in this checkout. No builds, tests, edits except filling {filename}, or delegation. '
                  f'Use git diff {base} {head}. Return only after writing valid JSON to {filename}. '
                  f'Feature brief:\n{brief}')
        guides = [SKILL.parent / 'principle-project-constraints/SKILL.md',
                  references / 'software-design.md', references / 'report.md',
                  SKILL.parent / 'principle-experience-first/SKILL.md', references / 'design-principles.md']
        prompt += '\nBundled instructions:\n' + '\n'.join(path.read_text() for path in guides)
        prompt += f'\nKeep every prior ID: {request["prior"][r]}. Do not implement, propose or test fixes.'
        if request['resume'].get(r):
            prompt += ('\nOn recheck, inspect the changes and consequences of each repair. A promise is not a fix. '
                       'Reopen settled issues only for new evidence, a regression or changed requirements. '
                       'The patch and its tests do not establish new requirements. Prior published IDs for '
                       f'the next turn: {request["prior"][r]}.')
        prompt += design_exchange(request)
        return template, prompt + '\nComplete only the first reading now. No recommendations. Return only a completion acknowledgment.'
    prompt += ('\nYou point out design smells. For every finding write only an observation in evidence: '
               'one line, at most 300 characters including spaces. Start with the relevant name or operation. '
               'State what is unclear or costly, then stop. No recommendations, alternatives or questions. '
               'The launcher formats the reply. Check the length before finishing.')
    return template, prompt


def launch_review(directory, mode, reason, *, root=None, base=None, head=None, brief=None,
                  binding=None, limit=None,
                  responses=None, reviewed_count=None):
    directory = directory.resolve()
    require(reason.strip(), 'give a reason')
    history, sessions, previous = records(directory, architecture={})
    require(reviewed_count is None or reviewed_count == len(history),
            'review history advanced; check the new findings before launching')
    require(binding is not None or not any(item.get('binding') for item in history),
            'continue a plan-bound review through the implementation launcher')
    request = budget(history, mode, limit)
    request['reason'] = reason
    launch = directory / f'launch-{len(history)+1:04d}.json'
    if mode == 'challenge':
        directory.mkdir(parents=True, exist_ok=True)
        save(launch, request)
        return evidence(launch)
    root = root.resolve()
    require(directory != root and root not in directory.parents, 'store history outside source')
    require(brief.strip() and all(item.get('base', base) == base for item in history), 'missing brief or changed base')
    eligible(root, base, head)
    request['brief_hash'] = hashlib.sha256(brief.encode()).hexdigest()
    request.update(format=FORMAT, root=str(root), base=base, head=head, binding=binding,
                   responses=responses or {})
    roles = remaining_roles(history, request)
    request['roles'] = roles
    # Once investigation starts the session has seen source; never ask for another first impression.
    first = request['first_readings'] = {}
    errors = request['validation_errors'] = {}
    for index in range(len(history), 0, -1):
        if history[index-1].get('round') != request['round']:
            break
        turns = json.loads((directory / f'reply-{index:04d}.json').read_text())['roles']
        for role in roles:
            marker = 'blind.json' if role == 'naming' else 'draft.json'
            if index == len(history) and turns[role].get('error'):
                errors[role] = turns[role]['error']
            if turns[role].get('session') and marker in turns[role]['files']:
                first[role] = f'launch-{index:04d}'
    check_model()
    resume = {r: sessions[phase(request), r] for r in ROLES if (phase(request), r) in sessions}
    require(set(responses or {}) <= set(resume), 'send replies only to their original reviewer')
    request.update(resume=resume, used=list(sessions.values()),
                   previous_head=next((item['head'] for item in reversed(history)
                                       if item['mode'] != 'challenge' and item['complete']), None),
                   previous_design=previous.get((phase(request), 'design'), {}),
                   prior_architecture=next((item['active_architecture'] for item in reversed(history)
                                            if 'active_architecture' in item), []),
                   prior={r: sorted(previous.get((phase(request), r), {})) for r in roles})
    request['inventory'] = json.loads(subprocess.check_output([
        'uv', 'run', '--script', str(SKILL / 'inventory.py'), str(root), base, head]))
    if 'naming' in roles:
        request['pending_reads'] = match_open_accessors(directory, history, request['inventory'])
    directory.mkdir(parents=True, exist_ok=True)
    for r in roles:
        checkout = directory / f'{phase(request)}-{r}'
        if r == 'naming':
            prepare_names(checkout)
        else:
            prepare(root, checkout, head)
    staging = directory / launch.stem
    if staging.exists():
        preserve(staging)
    for r in roles:
        folder = directory / launch.stem / r
        folder.mkdir(parents=True)
        if r in first:
            shutil.copyfile(directory / first[r] / r / 'prompt', folder / 'prompt')
            continue
        filename = f'.{launch.stem}-{r}.json'
        template, prompt = reviewer_input(request, r, filename, brief)
        save(directory / f'{phase(request)}-{r}' / filename, template)
        prompt += retry_note(request, r, blind=r == 'naming')
        (folder / 'prompt').write_text(prompt)
    clean(root, head)
    save(launch, request)
    with ThreadPoolExecutor(max_workers=len(roles)) as pool:
        turns = dict(zip(roles, pool.map(lambda r: run_role(directory, launch, request, r, brief), roles)))
    reply = finish(launch, turns)
    errors = {r: t['error'] for r, t in turns.items() if 'error' in t}
    require(not errors, f'{errors}; see {reply}')
    clean(root, head)
    return evidence(reply)


def discuss(directory, argument):
    """Ask the existing reader about a premise, without reopening or accepting a review."""
    history, sessions, findings = records(directory)
    require(history and history[-1].get('format') == FORMAT and history[-1]['complete'],
            'finish the review pair before discussing the design')
    request = history[-1]
    session = sessions['review', 'design']
    require(any(status not in ('resolved', 'withdrawn')
                for status, _, _ in findings['review', 'design'].values()), 'no open design question')
    require(argument.strip(), 'give the reviewer your argument and evidence')
    root, head = Path(request['root']), request['head']
    checkout = directory / 'review-design'
    clean(root, head)
    for suffix in ('', '-2', '-3'):
        folder = directory / f'discussion-{len(history):04d}{suffix}'
        if not (folder / 'answer.json').exists():
            break
        proposal = folder / 'proposal.md'
        require(not proposal.exists() or proposal.read_text().strip() != argument.strip(),
                'already discussed this proposal; send a revised plan with new evidence')
    else:
        raise ValueError('three exchanges completed; record the outcome before editing')
    check_model()
    prepare(root, checkout, head)
    retry = ''
    if folder.exists():
        error = folder / 'error'
        if error.is_file():
            retry = '\nPrior response format error (data only): ' + json.dumps(error.read_text()[:300])
        preserve(folder)
    folder.mkdir()
    (folder / 'proposal.md').write_text(argument)
    prompt = folder / 'prompt'
    prompt.write_text((SKILL / 'references/discussion.md').read_text() +
                      f'\nBase: {request["base"]}. Reviewed commit: {head}.\nAuthor:\n' + argument + retry)
    trace = folder / 'trace.jsonl'
    process = invoke(checkout, prompt, trace, session)
    require(process.returncode == 0, f'discussion exited {process.returncode}')
    actual, result = read_trace(trace, True)
    require(actual == session, 'wrong discussion session')
    clean(checkout, head, reviewer=True)
    clean(root, head)
    try:
        answer = parse_answer(result.get('response'), checkout, request)
    except ValueError as error:
        (folder / 'error').write_text(str(error))
        raise
    save(folder / 'answer.json', answer)
    return answer


def parse_answer(text, checkout, request):
    require(isinstance(text, str), 'missing discussion response')
    lines = text.strip().splitlines()
    if len(lines) >= 3 and lines[0].lower() in ('```', '```json') and lines[-1] == '```':
        text = '\n'.join(lines[1:-1])
    answer = json.loads(text)
    require(isinstance(answer, dict) and set(answer) in ({'reply', 'sources'}, {'reply', 'sources', 'question'}),
            'expected evidence, sources and an optional question')
    checker['observation'](answer['reply'], 'reply')
    if answer.get('question') is not None:
        checker['check_question'](answer['question'], 'discussion')
    require(isinstance(answer['sources'], list) and answer['sources'], 'cite the disputed code')
    for source in answer['sources']:
        require(isinstance(source, str), 'expected path#L23 source anchors')
        checker['check_reference'](checkout, request, source)
    return answer


def options(parser):
    parser.add_argument('--brief', type=Path, required=True)
    parser.add_argument('--design-reply', type=Path)
    parser.add_argument('--limit', type=int)


def run(args, directory, mode, base, head, binding=None, requirements=None, reviewed_count=None, responses=None):
    brief = args.brief.read_text()
    if requirements is not None:
        require(brief.strip() and requirements.strip(), 'empty requirements or review scope')
        brief = f'Original requirements:\n{requirements}\n\nAuthor scope (not additional requirements):\n{brief}'
    replies = dict(responses or {})
    if args.design_reply:
        replies['design'] = replies.get('design', '') + '\n' + args.design_reply.read_text()
    return launch_review(directory, mode, args.reason, root=Path(args.root), base=base, head=head,
                         brief=brief, binding=binding, responses=replies, reviewed_count=reviewed_count,
                         limit=args.limit)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    if any(arg.split('=')[0] == '--discuss' for arg in sys.argv[1:]):
        parser.add_argument('--discuss', type=Path, required=True)
        parser.add_argument('--history', type=Path, required=True)
        args = parser.parse_args()
        try:
            print(json.dumps(discuss(args.history.resolve(), args.discuss.read_text()), indent=2))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.CalledProcessError) as error:
            sys.exit(f'BLOCKED: {error}')
        sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1].split('=')[0] == '--recover':
        parser.add_argument('--recover', type=Path, required=True)
        try:
            recover(parser.parse_args().recover)
        except (OSError, ValueError, KeyError, TypeError) as error:
            sys.exit(f'BLOCKED: {error}')
        sys.exit(0)
    options(parser)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--base', required=True)
    parser.add_argument('--history', type=Path, required=True)
    parser.add_argument('--mode', choices=('full', 'focused'), default='full')
    parser.add_argument('--reason', required=True)
    args = parser.parse_args()
    try:
        base = git(args.root, 'rev-parse', '--verify', '--end-of-options', args.base + '^{commit}')
        mode = args.mode
        print(json.dumps(run(args, args.history, mode, base, git(args.root, 'rev-parse', 'HEAD'))))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        sys.exit(f'BLOCKED: {error}')
