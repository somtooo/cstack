"""Validate the evidence a reviewer supplies. Judgment stays with the reader."""
import re
import subprocess
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote


def require(condition, message):
    if not condition:
        raise ValueError(message)


def meaningful(text):
    return isinstance(text, str) and len(text.strip()) >= 12 and not re.match(
            r'(?i)^\s*(TODO|TBD)\b|^\s*(placeholder|<fill[^>]*>)\s*$', text)


PRESCRIPTION = re.compile(
    r'\b(?:should|ought to|recommend(?:ed|ation|s)?|suggest(?:ion|ed)? (?:using|adding|changing)|'
    r'consider (?:using|adding|moving|renaming|replacing)|could (?:be|use|add|move|instead)|'
    r'(?:I|we) (?:propose|suggest)|'
    r"(?:I|we)(?: (?:would|could)|['’]d) (?:use|add|move|remove|replace|rename|extract|introduce|split|prefer|keep|make)|"
    r'better (?:name|approach|solution)|fix by|rename .{1,80} to)\b|'
    r'(?:^|[.!:]\s+)\s*(?:use|add|move|remove|replace|rename|extract|introduce|split|prefer|keep|make)\s+',
    re.I | re.M)


def observation(text):
    require(meaningful(text), 'missing observation')
    require('?' not in text and not PRESCRIPTION.search(text),
            'observations only: no questions, recommendations or proposed fixes')


def published_rows(report, prior):
    for row in report['findings']:
        investigation = report.get('investigations', {}).get(row['id'], {})
        if 'mistake' in investigation:
            if row['id'] in prior:
                yield dict(row, status='withdrawn', evidence=investigation['mistake']['contradiction'])
        else:
            yield row


def render_findings(report, root):
    blocks = []
    sites = {entry['finding']: entry['sites'] for concept in report.get('concepts', [])
             for entry in concept['maintenance']}
    for finding in published_rows(report, ()):
        status = finding['status']
        if status in ('resolved', 'withdrawn'):
            continue
        investigation = report.get('investigations', {}).get(finding['id'], {})
        detail = investigation.get('detail', '')
        sources = dict.fromkeys([*finding['sources'], *sites.get(finding['id'], [])])
        if detail:
            sources.update(dict.fromkeys(investigation['sources']))
        locations = ', '.join(
            f"`{source}`" if source.startswith('base:') else f"[{source}]({quote(str(root / source), safe='/#')})"
            for source in sources
        )
        if report['role'] == 'naming':
            suffix = " I think there's a design smell here." if finding['smell'] else ''
            blocks.append(f"{finding['id']} · {locations}\n\n{finding['evidence']}{suffix}")
            continue
        question = {'problem': 'Why does the design work this way?',
                    'risk': 'What makes this assumption safe?',
                    'ambiguity': 'Which requirement calls for this behavior?'}[status]
        text = ' '.join(filter(None, (finding['evidence'], detail, question)))
        blocks.append(f"{finding['id']} · {locations}\n\n{text}")
    return '\n\n'.join(blocks) + '\n' if blocks else 'No open concerns.\n'


def attach_locations(report, request):
    """Restore source evidence without showing it to the naming reader."""
    require(set(report) == {'role', 'audit', 'findings'}, 'unexpected naming report fields')
    report.update(base=request['base'], head=request['head'])
    symbols = {s['id']: s for s in request['inventory']['symbols']}
    sources = {}
    for row in report['audit']:
        symbol = symbols[row['id']]
        require(all(row[field] == symbol[field] for field in ('kind', 'symbol')), 'changed declaration')
        row['anchor'] = symbol['anchor']
        if row.get('finding'):
            sources.setdefault(row['finding'], []).append(row['anchor'])
    for finding in report['findings']:
        require(set(finding) == {'id', 'status', 'evidence'}, 'only ID, status and evidence allowed')
        finding['sources'] = sources.get(finding['id'], [])


def check_investigation(rows, report, root):
    expected = {row['id']: row for row in report['audit'] if row.get('finding')}
    require(isinstance(rows, list), 'expected private naming evidence')
    smells = set()
    for row in rows:
        original = expected.pop(row['id'], None)
        require(original and type(row.get('smell')) is bool and meaningful(row.get('evidence')),
                'missing or duplicate investigation or invalid verdict')
        sources = row['sources']
        require(isinstance(sources, list) and original['anchor'] in sources, 'cite the flagged declaration')
        require(len(set(sources)) > 1 or meaningful(row.get('no_caller')), 'missing caller evidence')
        for source in sources:
            check_anchor(root, report['head'], source)
        if row['smell']:
            smells.add(original['finding'])
    require(not expected, f'uninvestigated names: {sorted(expected)}')
    for finding in report['findings']:
        finding['smell'] = finding['id'] in smells


@lru_cache(maxsize=512)
def line_count(root, commit, path):
    return len(subprocess.check_output(['git', '--no-pager', 'show', f'{commit}:{path}'], cwd=root).splitlines())


def check_anchor(root, commit, value):
    match = re.fullmatch(r'([^:#]+)#L([1-9]\d*)', value)
    require(match and int(match[2]) <= line_count(root, commit, match[1]), f'invalid source: {value}')


def check_reference(root, request, source):
    commit = request['base'] if source.startswith('base:') else request['head']
    check_anchor(root, commit, source.removeprefix('base:'))


PRINCIPLES = re.findall(r'^## ([a-z]+) — ',
    (Path(__file__).parent / 'references/design-principles.md').read_text(), re.M)


def check_investigations(report, request, root):
    rows = report['investigations']
    findings = {item['id']: item for item in report['findings']}
    require(isinstance(rows, dict) and rows.keys() == findings.keys(), 'investigate every concern including closures')
    for key, row in rows.items():
        require(set(row) in ({'sources', 'evidence'}, {'sources', 'evidence', 'detail'},
                             {'sources', 'evidence', 'mistake'}), f'{key}: invalid investigation')
        require(meaningful(row['evidence']), f'{key}: missing investigation evidence')
        require(isinstance(row['sources'], list) and row['sources'], f'{key}: cite the investigation')
        for source in row['sources']:
            check_reference(root, request, source)
        if findings[key]['status'] in ('resolved', 'withdrawn'):
            require(set(row) == {'sources', 'evidence'}, f'{key}: verify the closure')
        if 'mistake' in row:
            mistake = row['mistake']
            require(isinstance(mistake, dict) and set(mistake) == {'premise', 'contradiction'}
                    and meaningful(mistake['premise']) and mistake['premise'] in findings[key]['evidence']
                    and meaningful(mistake['contradiction']) and mistake['contradiction'] != mistake['premise'],
                    f'{key}: quote the mistaken premise and explain the contradicting fact')
        if 'detail' in row:
            observation(row['detail'])
            require(len(row['detail']) <= 200 and len(row['detail'].splitlines()) == 1,
                    f'{key}: one additional fact, at most 200 characters')


def check_map(report, request, root, disputed):
    units = request['inventory']['coverage']
    require(report['coverage'] == units, 'changed coverage inventory')
    expected = {unit['id'] for unit in units}
    covered, linked, answers = set(), set(), set()

    repeated = set()
    require(isinstance(report['concepts'], list) and report['concepts'], 'missing concept map')
    for row in report['concepts']:
        for field in ('responsibility', 'precedent', 'obligations', 'check'):
            require(meaningful(row[field]), f'incomplete concept: {field}')
        answer = (row['obligations'].strip(), row['check'].strip())
        require(answer not in answers, 'repeated concept assessment')
        answers.add(answer)
        require(isinstance(row['units'], list), 'expected coverage IDs')
        covered.update(row['units'])
        require(isinstance(row['concerns'], list), 'link concerns to concepts')
        linked.update(row['concerns'])
        require(isinstance(row['maintenance'], list), 'list the repeated obligations for each responsibility')
        for decision in row['maintenance']:
            key = decision['finding']
            require(key in disputed and key in row['concerns'] and key not in repeated and meaningful(decision['decision']),
                    'link distinct repeated decisions to separate observations')
            require(isinstance(decision['sites'], list) and len(set(decision['sites'])) >= 2,
                    'cite distinct sites for repeated work')
            for site in decision['sites']:
                check_anchor(root, request['head'], site)
            repeated.add(key)
        require(isinstance(row['guards'], list), 'expected guard evidence')
        for guard in row['guards']:
            require(meaningful(guard['effect']), 'explain skipped work')
            check_anchor(root, request['head'], guard['guard'])
            check_reference(root, request, guard['skipped'])
        require(isinstance(row['sources'], list) and row['sources'], 'cite concept evidence')
        if row.get('caller'):
            caller = row['caller']
            check_reference(root, request, caller)
            require(any(source.removeprefix('base:') != caller.removeprefix('base:') for source in row['sources']),
                    'cite a definition distinct from the caller')
        else:
            require(meaningful(row.get('no_caller')), 'cite a caller or explain why none exists')
        for source in row['sources']:
            check_reference(root, request, source)
    require(covered == expected, f'coverage mismatch: {sorted(expected ^ covered)}')
    require(repeated == set(report['principles']['amplification']), 'account for every repeated decision')
    require(linked == disputed, 'link every open design finding to its responsibility')


def check_survey(report, request, root):
    check(report, request, 'design', root, first_reading=True)


def check_continuity(survey, report):
    for field in ('path', 'before', 'after', 'coverage'):
        require(survey[field] == report[field], 'keep the original caller path and coverage')
    original = survey['findings']
    require(len(report['findings']) >= len(original), 'keep the original observations unchanged')
    for old, new in zip(original, report['findings']):
        reopened = (old['status'] in ('resolved', 'withdrawn') and old['id'] == new['id']
                    and new['status'] in ('problem', 'risk', 'ambiguity')
                                        and new['evidence'].strip() != old['evidence'].strip())
        require(old == new or reopened, 'keep the original observations unchanged')
    for name, ids in survey['principles'].items():
        require(set(ids) <= set(report['principles'][name]), 'keep the first principle links')
    require(len(report['concepts']) >= len(survey['concepts']), 'missing original concepts')
    for old, new in zip(survey['concepts'], report['concepts']):
        original = old['maintenance']
        require(new['maintenance'][:len(original)] == original, 'keep the original repeated decisions')
        require(set(old['concerns']) <= set(new['concerns'])
                and dict(new, concerns=old['concerns'], maintenance=original) == old,
                'keep the first responsibility and its evidence')


def check(report, request, role, root, *, first_reading=False):
    head, base = request['head'], request['base']
    for key, expected in [('role', role), ('base', base), ('head', head)]:
        require(report.get(key) == expected, f'wrong {key}')

    if role == 'design':
        require(set(report) - {'repair_coverage'} == {'role', 'base', 'head', 'path', 'before', 'after', 'findings', 'coverage', 'concepts', 'principles', 'investigations'},
                'unexpected design report fields')
        require(meaningful(report.get('path')), 'describe the caller path')
        check_anchor(root, base, report['before'].removeprefix('base:'))
        check_anchor(root, head, report['after'])
    prior = request['prior'].get(role, [])
    ids, disputed = set(), set()
    require(isinstance(report['findings'], list), 'findings must be an array')
    for finding in report['findings']:
        require(set(finding) == {'id', 'status', 'evidence', 'sources'}, 'unexpected finding fields')
        key = finding['id']
        require(re.fullmatch(role[0].upper() + r'[1-9]\d*', key) and key not in ids, f'invalid or repeated ID {key}')
        ids.add(key)
        if finding['status'] in ('resolved', 'withdrawn'):
            require(key in prior, 'only previous findings can close')
        else:
            require(finding['status'] in ('problem', 'risk', 'ambiguity'), 'unknown status')
            disputed.add(key)
        observation(finding['evidence'])
        require(len(finding['evidence']) <= 300 and len(finding['evidence'].splitlines()) == 1,
                f'{key}: one observation, at most 300 characters')
        if role == 'design':
            require(isinstance(finding['sources'], list) and finding['sources'], f'{key}: missing source')
            for source in finding['sources']:
                check_anchor(root, head, source)
        elif key in disputed:
            require(finding['status'] == 'ambiguity' and finding['sources'], f'{key}: link ambiguity to its row')
    require(set(prior) <= ids, 'account for earlier IDs')
    if role == 'design':
        principles = report['principles']
        require(PRINCIPLES and isinstance(principles, dict) and set(principles) == set(PRINCIPLES)
                and all(isinstance(ids, list) for ids in principles.values()), 'read every principle')
        require(set().union(*principles.values()) == disputed, 'link each open concern to a principle')
        check_map(report, request, root, disputed)
        if first_reading:
            require(report['investigations'] == {}, 'investigate after the first reading')
        else:
            check_investigations(report, request, root)
    if role == 'naming':
        symbols = {symbol['id']: symbol for symbol in request['inventory']['symbols']}
        answers = {}
        require(isinstance(report['audit'], list), 'audit must be an array')
        for row in report['audit']:
            symbol = symbols.pop(row['id'], None)
            require(symbol and row['anchor'] == symbol['anchor'], 'wrong, duplicate or unknown symbol')
            require(set(row) <= {'id', 'kind', 'symbol', 'anchor', 'assessment', 'verdict', 'finding'},
                    'unexpected audit fields')
            observation(row['assessment'])
            answer = ' '.join(row['assessment'].lower().split())
            identity = (symbol['kind'], row.get('finding') or symbol['symbol'].split('::')[-1])
            require(answers.setdefault(answer, identity) == identity,
                    f"missing or repeated assessment for row {row['id']}")
            if row['verdict'] == 'clear':
                require(not row.get('finding'), 'clear row has a finding')
            else:
                require(row['verdict'] == 'ambiguity' and row['finding'] in disputed,
                        'disputed symbol needs an open finding')
        require(not symbols, f'missing inventory rows: {sorted(symbols)}')
    return sorted(ids)
