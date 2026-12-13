#!/usr/bin/env python3
"""Run one authorized review in a dedicated checkout, including the reviewer's self-check."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


SKILL = Path(__file__).resolve().parent


def run_turn(root, name, prompt, session=None):
    folder = root / '.design-review'
    command = ['agy', '--model', 'gemini-4-neon-high', '--effort', 'high',
               '--mode', 'auto', '--sandbox', '--output-format', 'stream-json']
    if session:
        command.extend(['--conversation', session])
    with (folder / f'{name}.prompt').open('x') as output:
        output.write(prompt)
    trace = folder / f'{name}.jsonl'
    with trace.open('x') as output:
        subprocess.run([*command, '-p', prompt], cwd=root, stdin=subprocess.DEVNULL,
                       stdout=output, check=True)
    return successful_session(trace, session)


def successful_session(trace, expected=None):
    with trace.open() as stream:
        first = json.loads(stream.readline())
        last = None
        for line in stream:
            if line.strip():
                last = line
    session = first.get('conversation_id')
    end = json.loads(last) if last else {}
    result = end.get('result', {})
    if (first.get('event') != 'init' or not session or expected and expected != session
            or end.get('event') != 'result' or result.get('status') != 'SUCCESS'
            or result.get('conversation_id') != session):
        raise ValueError(f'Incomplete review or unexpected session: {trace}')
    return session


def findings(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'Expected a regular report: {path}')
    text = path.read_text()
    ids = set(re.findall(r'^#{2,4}[ \t]+F-?([1-9]\d*)\b', text, re.M))
    if not ids and not re.search(r'^No findings\.$', text, re.M):
        raise ValueError(f'Expected F-number headings or No findings. in {path}')
    return ids


def evidence(path):
    if path.is_symlink() or not path.is_file() or not path.stat().st_size:
        raise ValueError(f'Missing or invalid review artifact: {path}')
    return {'path': str(path.resolve()), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def completion(root, mode, base, commit, request):
    folder = root / '.design-review'
    draft, report = folder / 'draft.md', root / 'design-review.md'
    trace = folder / 'draft.jsonl'
    session = successful_session(trace)
    ids = findings(draft)
    if ids != findings(report):
        raise ValueError('Account for every draft finding by ID')
    files = {'draft': draft, 'report': report, 'draft_trace': trace, 'prompt': folder / 'draft.prompt'}
    if ids:
        defense = folder / 'defense.jsonl'
        successful_session(defense, session)
        if defense.read_bytes() == trace.read_bytes():
            raise ValueError('Defense must not replay the draft trace')
        files.update(trace=defense, defense_prompt=folder / 'defense.prompt')
    else:
        if report.read_bytes() != draft.read_bytes():
            raise ValueError('Unchallenged report differs from the draft')
        files['trace'] = trace
    return dict(mode=mode, base=base, commit=commit, request=request, session=session,
                findings=sorted(f'F{number}' for number in ids),
                files={name: evidence(path) for name, path in files.items()})


def read_completion(path, request, mode):
    if path.name != 'completed.json' or path.parent.name != '.design-review' or path.is_symlink():
        raise ValueError('Expected the runner’s .design-review/completed.json')
    saved = json.loads(path.read_text())
    actual = completion(path.parent.parent, mode, saved['base'], saved['commit'], evidence(request))
    if saved != actual:
        raise ValueError('Review evidence, mode or request does not match completion')
    return actual


def review(root, brief, mode, session=None, independent_of=None):
    folder = root / '.design-review'
    draft = folder / 'draft.md'
    final = root / 'design-review.md'
    if folder.is_symlink() or any(p.exists() or p.is_symlink() for p in (draft, final, folder / 'completed.json')):
        raise ValueError('Use a separate checkout without a previous review')
    folder.mkdir(exist_ok=True)
    prompt = (f'Read {SKILL / "SKILL.md"}. Perform a {mode} review.\n{brief}\n\n'
              'Write the complete report to .design-review/draft.md. Stop after the draft. '
              'Use ### F1 etc. only for open findings. Record closed IDs as bullets outside '
              'Findings. If none remain, put No findings. alone under ## Findings. '
              'A separate turn will challenge any findings before delivery. For full review, '
              'complete the working records and run check-design-review.py with --draft, '
              '--root, --commit and --base. Fix validation errors before stopping.')
    session = run_turn(root, 'draft', prompt, session)
    if session == independent_of:
        raise ValueError('Expected an independent reviewer')
    ids = findings(draft)
    original = draft.read_bytes()
    if final.exists() or final.is_symlink():
        raise ValueError('Unexpected final report before delivery')
    if ids:
        challenge = (SKILL / 'references/defend-review.md').read_text()
        run_turn(root, 'defense', challenge + '\nThe draft is .design-review/draft.md. Preserve it. '
                 'Write the complete corrected report to design-review.md. Keep every ID as a '
                 'finding heading, even if withdrawn. Keep the same limits. For full reviews, '
                 'update the working records and run the final checker.', session)
        if draft.read_bytes() != original or findings(final) != ids:
            raise ValueError('Draft changed or findings added or lost during correction')
    else:
        with final.open('xb') as output:
            output.write(original)
    return session


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--brief', type=Path, required=True)
    parser.add_argument('--mode', choices=('focused', 'full'), required=True)
    parser.add_argument('--request', type=Path, help='bind the completed review to this request file')
    parser.add_argument('--conversation')
    parser.add_argument('--independent-of')
    parser.add_argument('--base', help='original feature base, required for full or recorded reviews')
    args = parser.parse_args()
    if args.conversation and args.conversation == args.independent_of:
        parser.error('cannot resume the reviewer you must be independent of')
    if (args.mode == 'full' or args.request) and not args.base:
        parser.error('full or recorded review needs --base')
    try:
        root = args.root.resolve()
        head = subprocess.check_output(['git', '--no-pager', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
        if subprocess.check_output(['git', '--no-pager', 'status', '--porcelain', '--untracked-files=no'], cwd=root):
            raise ValueError('Review checkout has tracked changes')
        request = evidence(args.request) if args.request else None
        brief = args.brief.read_text() + f'\nCandidate: {head}'
        if args.base:
            args.base = subprocess.check_output(['git', '--no-pager', 'rev-parse', '--verify',
                                                 '--end-of-options', f'{args.base}^{{commit}}'],
                                                cwd=root, text=True).strip()
            subprocess.run(['git', '--no-pager', 'merge-base', '--is-ancestor', args.base, head], cwd=root, check=True)
            if args.mode == 'full' and args.base == head:
                raise ValueError('Full review needs a feature commit after the base')
            brief += f'\nBase: {args.base}'
        session = review(root, brief, args.mode, args.conversation, args.independent_of)
        if args.mode == 'full':
            try:
                subprocess.run([sys.executable, str(SKILL / 'check-design-review.py'), '--root', str(root),
                                '--commit', head, '--base', args.base], check=True)
            except subprocess.CalledProcessError:
                (root / 'design-review.md').rename(root / '.design-review/invalid-report.md')
                raise
        if subprocess.check_output(['git', '--no-pager', 'rev-parse', 'HEAD'], cwd=root, text=True).strip() != head:
            raise ValueError('Review checkout changed commits')
        subprocess.run(['git', '--no-pager', 'diff', '--quiet', 'HEAD'], cwd=root, check=True)
        record = completion(root, args.mode, args.base, head, request)
        result = root / '.design-review/completed.json'
        with result.open('x') as output:
            json.dump(record, output, indent=2)
        print(json.dumps(dict(session=session, result=str(result), report=str(root / 'design-review.md'))))
    except subprocess.CalledProcessError as error:
        sys.exit(f'BLOCKED: {error.cmd[0]} exited {error.returncode}; keep the traces and do not use the draft')
    except (ValueError, OSError) as error:
        sys.exit(f'BLOCKED: {error}')
