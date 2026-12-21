#!/usr/bin/env python3
"""Record a bounded product decision before edits; check its scope afterward.

This guides judgment. It does not prove that an answer is true or a design is good.
Run from the source repository; keep records outside source or in an ignored folder.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value, name):
    require(isinstance(value, str) and value.strip()
            and not re.fullmatch(r'TODO|TBD|placeholder|pending step|<fill[^>]*>', value.strip(), re.I),
            f'answer {name} in plain English')


def git(root, *arguments):
    return subprocess.check_output(['git', '--no-pager', *arguments], cwd=root)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def artifact(path):
    path = Path(path).resolve()
    require(path.is_file() and path.read_bytes().strip(), f'missing or empty input: {path}')
    return {'path': str(path), 'sha256': sha(path.read_bytes())}


def verify(value):
    require(isinstance(value, dict) and artifact(value.get('path', '')) == value,
            'an input changed; reconsider the decision and retain a new record')


def repository_root(root):
    root = Path(root).resolve()
    require(Path(os.fsdecode(git(root, 'rev-parse', '--show-toplevel')).strip()).resolve() == root,
            '--root must name the repository root')
    return root


def source(root):
    root = repository_root(root)
    require(not any(row.startswith(b'160000 ') for row in git(root, 'ls-files', '--stage', '-z').split(b'\0')),
            'submodule contents are not covered')
    names = sorted(set(git(root, 'ls-files', '--cached', '--others', '--exclude-standard', '-z').split(b'\0')) - {b''})
    files = {}
    for name in names:
        path = root / os.fsdecode(name)
        if path.is_symlink():
            value = ['link', os.readlink(path)]
        elif path.is_file():
            value = ['file', path.stat().st_mode & 0o777, sha(path.read_bytes())]
        elif not path.exists():
            value = ['deleted']
        else:
            raise ValueError(f'unsupported source entry: {path}')
        files[os.fsdecode(name)] = value
    return {'root': str(root), 'head': git(root, 'rev-parse', 'HEAD').decode().strip(),
            'scheme': 'decision-v1', 'files': files}


def outside_source(path, root):
    path, root = Path(path).resolve(), repository_root(root)
    if path.is_relative_to(root):
        relative = str(path.relative_to(root))
        tracked = subprocess.run(['git', 'ls-files', '--error-unmatch', '--', relative], cwd=root,
                                 capture_output=True).returncode == 0
        ignored = subprocess.run(['git', 'check-ignore', '-q', '--', relative], cwd=root).returncode == 0
        require(not tracked and ignored, 'keep decision records outside source or in an ignored folder')


def write_new(path, value):
    with Path(path).open('x') as output:
        output.write(json.dumps(value, indent=2) + '\n')


def strings(values, name, nonempty=False):
    require(isinstance(values, list) and (values or not nonempty), f'{name} must be a list')
    for value in values:
        text(value, name)


def normalize(passage):
    return ' '.join(passage.split())


def quoted(passage, document, label):
    text(passage, label)
    require(normalize(passage) in normalize(document),
            f'{label} must quote the supplied document')


def check_case(case, brief, evidence):
    require(isinstance(case, dict), 'each addition needs a supported scenario')
    text(case.get('scenario'), 'what someone can do or rely on')
    text(case.get('reason'), 'what would go wrong without this addition')
    quoted(case.get('requirement'), brief, 'requirement')
    basis = case.get('basis')
    if basis == 'brief':
        quoted(case['scenario'], brief, 'scenario')
        return
    require(basis in ('contract', 'production', 'safety', 'maintenance'),
            'use the brief, a contract, a production path, a safety obligation or a maintenance task; '
            'a test or hypothesis alone cannot justify an addition')
    source = case.get('source')
    require(isinstance(source, str) and source in evidence, 'cite a retained evidence file for this scenario')
    quoted(case.get('support'), Path(source).read_text(), 'support')


def check_comparison(record, brief, sources):
    require(isinstance(record, dict), 'supply a design comparison')
    text(record.get('project_search'), 'which project guidance and contracts apply')
    constraints = record.get('constraints')
    require(isinstance(constraints, list), 'list project constraints, even if empty')
    for item in constraints:
        require(isinstance(item, dict) and item.get('kind') in ('required', 'preference', 'assumption'),
                'classify each constraint')
        source = item.get('source')
        require(source == 'brief' or isinstance(source, str) and source in sources,
                'cite the brief or a retained project source')
        quoted(item.get('quote'), brief if source == 'brief' else Path(source).read_text(), 'constraint')
        text(item.get('effect'), 'where the constraint applies and how it affects the choice')
    outcomes = record.get('outcomes')
    require(isinstance(outcomes, dict) and outcomes, 'quote the outcomes being compared')
    for key, passage in outcomes.items():
        text(key, 'outcome ID')
        quoted(passage, brief, 'outcome')
    for name in ('narrower', 'alternative'):
        option = record.get(name)
        require(isinstance(option, dict), f'describe {name}')
        for field in ('design', 'benefit', 'cost'):
            text(option.get(field), f'{name} {field}')
        coverage = option.get('coverage')
        require(isinstance(coverage, dict) and coverage.keys() == outcomes.keys(),
                f'{name} must address the same outcomes')
        for key, explanation in coverage.items():
            text(explanation, f'{name} mechanism or remaining gap for {key}')
    require(record['narrower']['design'].strip() != record['alternative']['design'].strip(),
            'compare distinct designs')
    require(record.get('chosen') in ('narrower', 'alternative'), 'select one design')
    text(record.get('reason'), 'why the cost is worth paying and what would change the choice')


RECEIPT_VERSION = 3


def validate(plan, *, receipt_version=RECEIPT_VERSION):
    require(isinstance(plan, dict) and plan.get('version') == 1, 'unsupported decision format')
    require(plan.get('status') == 'ready', 'decision is still draft or blocked')
    verify(plan.get('requirements'))
    text(plan.get('goal'), 'the user outcome')
    strings(plan.get('leave_alone'), 'what must remain unchanged', True)
    problem = plan.get('problem', {})
    require(isinstance(problem, dict), 'problem must be an object')
    for name in ('user_action', 'expected', 'observed', 'requirement'):
        text(problem.get(name), name)
    cause = problem.get('cause')
    require(cause in ('user-request', 'feature-regression', 'required-prerequisite', 'unrelated', 'unverified'),
            'classify the cause')
    evidence = problem.get('evidence')
    require(isinstance(evidence, list) and evidence, 'retain defining evidence or reproduction notes')
    for item in evidence:
        verify(item)
    choice = plan.get('choice')
    require(choice in ('remove', 'reuse', 'local-change', 'rewrite', 'defer'), 'choose an approach')
    require(cause not in ('unrelated', 'unverified') or choice == 'defer',
            'do not repair an unrelated or unverified claim as part of this feature')
    brief = Path(plan['requirements']['path']).read_text()
    if choice != 'defer':
        quoted(problem['requirement'], brief, 'requirement')
    sources = {item['path'] for item in evidence}
    comparison = plan.get('comparison')
    compared_outcomes = set()
    if comparison is not None:
        verify(comparison)
        options = json.loads(Path(comparison['path']).read_text())
        check_comparison(options, brief, sources)
        compared_outcomes = {normalize(quote) for quote in options['outcomes'].values()}
    elif receipt_version >= 2 and cause == 'user-request' and choice in ('local-change', 'rewrite'):
        text(plan.get('mechanical'), 'comparison or why this edit involves no design choice')
    for name in ('simpler_option', 'reason', 'owner', 'trigger', 'validation'):
        text(plan.get(name), name)
    if choice in ('local-change', 'rewrite'):
        text(plan.get('why_simpler_is_insufficient'), 'why removal or existing behavior is insufficient')
    paths = plan.get('allowed_paths')
    strings(paths, 'allowed_paths', choice not in ('reuse', 'defer'))
    require(len(paths) == len(set(paths)), 'duplicate allowed path')
    for value in paths:
        path = Path(value)
        require(not path.is_absolute() and '..' not in path.parts and path.as_posix() == value
                and value not in ('.', '') and not any(char in value for char in '*?['),
                'allowed_paths must be exact repository-relative files, not directories or patterns')
    require(choice != 'defer' or not paths, 'a deferred finding must not authorize source edits')
    strings(plan.get('preserve'), 'preservation promises', True)
    complexity = plan.get('complexity', {})
    require(isinstance(complexity, dict), 'complexity must be an object')
    strings(complexity.get('removed'), 'complexity.removed')
    require(isinstance(complexity.get('added'), list), 'complexity.added must be a list')
    for addition in complexity['added']:
        check_case(addition, brief, sources)
        if receipt_version >= 3:
            require(compared_outcomes, 'complexity.added requires a design comparison, even for repairs')
            require(normalize(addition['requirement']) in compared_outcomes,
                    'each complexity.added requirement must match a full comparison outcome quote')
    tests = plan.get('tests', {})
    require(isinstance(tests, dict), 'tests must be an object')
    strings(tests.get('reuse'), 'tests.reuse')
    for name in ('add', 'remove'):
        require(isinstance(tests.get(name), list), f'tests.{name} must be a list')
        for item in tests[name]:
            require(isinstance(item, dict), f'tests.{name} needs named scenarios and reasons')
            text(item.get('scenario'), 'the test scenario')
            text(item.get('reason'), 'why a new test is needed or existing coverage is unnecessary')
            if name == 'add':
                check_case(item, brief, sources)


def check(receipt, root, *, delivery=False, require_changes=False):
    require(isinstance(receipt, dict) and receipt.get('version') in (1, 2, RECEIPT_VERSION), 'invalid decision receipt')
    plan = receipt.get('decision')
    validate(plan, receipt_version=receipt['version'])
    before = receipt.get('before', {})
    current = source(root)
    require(before.get('scheme') == 'decision-v1' and before.get('root') == current['root'],
            'decision belongs to another source root or fingerprint scheme')
    require(re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', before.get('head', '')) is not None,
            'decision needs the full source commit')
    subprocess.run(['git', 'merge-base', '--is-ancestor', before['head'], current['head']], cwd=root, check=True)
    require(isinstance(before.get('files'), dict), 'missing pre-edit source contents')
    changed = {path for path in set(before['files']) | set(current['files'])
               if before['files'].get(path) != current['files'].get(path)}
    extra = changed - set(plan['allowed_paths'])
    require(not extra, 'unplanned source changes: ' + ', '.join(sorted(extra)))
    if delivery:
        require(plan['choice'] != 'defer', 'a deferred decision cannot authorize delivery')
    if require_changes:
        require(changed, 'no edits since the decision; do not record a repair decision retrospectively')
    return sorted(changed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    comparison = commands.add_parser('compare', help='check alternatives against the same outcomes')
    comparison.add_argument('record', type=Path)
    comparison.add_argument('--requirements', type=Path, required=True)
    comparison.add_argument('--evidence', type=Path, action='append', default=[])
    scope = commands.add_parser('scope', help='check proposed exceptions before implementation')
    scope.add_argument('--requirements', type=Path, required=True)
    scope.add_argument('--cases', type=Path, required=True)
    scope.add_argument('--evidence', type=Path, action='append', default=[])
    initialize = commands.add_parser('init')
    initialize.add_argument('--requirements', required=True)
    initialize.add_argument('--out', required=True)
    record = commands.add_parser('record')
    record.add_argument('plan')
    record.add_argument('--out', required=True)
    inspect = commands.add_parser('check')
    inspect.add_argument('receipt')
    inspect.add_argument('--delivery', action='store_true', help='reject deferred decisions at delivery')
    for command in (initialize, record, inspect):
        command.add_argument('--root', default='.')
    args = parser.parse_args()
    if args.command == 'compare':
        check_comparison(json.loads(args.record.read_text()), args.requirements.read_text(),
                {str(path.resolve()) for path in args.evidence})
        print(json.dumps(artifact(args.record)))
    elif args.command == 'scope':
        cases = json.loads(args.cases.read_text())
        require(isinstance(cases, list) and cases, 'supply the proposed cases')
        brief = args.requirements.read_text()
        sources = {str(path.resolve()) for path in args.evidence}
        for case in cases:
            check_case(case, brief, sources)
        print('Passages found. Check that they actually justify each case.')
    elif args.command == 'init':
        outside_source(args.out, args.root)
        write_new(args.out, {'version': 1, 'status': 'draft', 'requirements': artifact(args.requirements),
                  'goal': '', 'leave_alone': [],
                  'problem': {'user_action': '', 'expected': '', 'observed': '', 'requirement': '',
                              'cause': 'unverified', 'evidence': []},
                  'comparison': None, 'mechanical': '',
                  'choice': '', 'simpler_option': '', 'reason': '', 'why_simpler_is_insufficient': '',
                  'owner': '', 'trigger': '', 'allowed_paths': [], 'preserve': [],
                  'complexity': {'added': [], 'removed': []},
                  'tests': {'reuse': [], 'add': [], 'remove': []}, 'validation': ''})
    elif args.command == 'record':
        outside_source(args.out, args.root)
        plan = json.loads(Path(args.plan).read_text())
        validate(plan)
        write_new(args.out, {'version': RECEIPT_VERSION, 'decision': plan, 'before': source(args.root)})
        print('RECORDED before edits. Read the reasoning; this is not design approval.')
    else:
        changed = check(json.loads(Path(args.receipt).read_text()), args.root, delivery=args.delivery)
        print('SCOPE CHECKED: ' + (', '.join(changed) or 'no source changes'))
        print('This checks recorded inputs and file scope, not correct reasoning or complete tests.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError) as error:
        print(f'DECISION BLOCKED: {error}', file=sys.stderr)
        sys.exit(1)
