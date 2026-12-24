"""Validate the evidence a reviewer supplies. Judgment stays with the reader."""
import re
import subprocess
from collections import Counter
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
    r'\b(?:should (?:we|be (?:renamed|moved|replaced|removed))|ought to|recommend(?:ed|ation|s)?|suggest(?:ion|ed)? (?:using|adding|changing)|'
    r'consider (?:using|adding|moving|renaming|replacing)|could (?:use|add|move|instead)|'
    r'(?:I|we) (?:propose|suggest)|'
    r"(?:I|we)(?: (?:would|could)|['’]d) (?:use|add|move|remove|replace|rename|extract|introduce|split|prefer|keep|make)|"
    r'better (?:name|approach|solution)|fix by|rename .{1,80} to)\b|'
    r'(?:^|[.!:]\s+)\s*(?:use|add|move|remove|replace|rename|extract|introduce|split|prefer|keep|make)\s+'
    r'(?=a\b|an\b|the\b|this\b|that\b|these\b|those\b|it\b|`)',
    re.I | re.M)


def quotes_request(quote, original):
    """Allow reflow, keeping the words, punctuation and case intact."""
    if not isinstance(quote, str):
        return False
    text = ' '.join(quote.split())
    return len(text) >= 4 and text in ' '.join(original.split())


def observation(text, field='observation'):
    require(meaningful(text), f'{field}: missing observation')
    prose = re.sub(r'`[^`]*`', '`code`', text)
    require(not prose.rstrip().endswith('?') and not PRESCRIPTION.search(prose),
            f'{field}: observations only: no questions, recommendations or proposed fixes')


def published_rows(report, prior):
    for row in report['findings']:
        investigation = report.get('investigations', {}).get(row['id'], {})
        if 'local_detail' in investigation and row['id'] not in prior:
            continue
        if 'mistake' in investigation:
            if row['id'] in prior:
                yield dict(row, status='withdrawn', evidence=investigation['mistake']['contradiction'])
        else:
            yield row


def public_observation(report, finding):
    investigation = report.get('investigations', {}).get(finding['id'], {})
    return ' '.join(filter(None, (finding['evidence'], investigation.get('detail'),
                                  investigation.get('reply'), investigation.get('question'))))


PRIORITIES = {'essential': 'Essential', 'decision': 'Design decision', 'edge': 'Proposed deferral'}


def priorities(report):
    return {row['id']: report['investigations'][row['id']]['priority']
            for row in published_rows(report, ())
            if row['status'] not in ('resolved', 'withdrawn')}


def render_findings(report, root):
    blocks = []
    architecture = []
    sites = {entry['finding']: entry['sites'] for concept in report.get('concepts', [])
             for entry in concept['maintenance']}
    def order(finding):
        priority = report.get('investigations', {}).get(finding['id'], {}).get('priority')
        return list(PRIORITIES).index(priority) if priority else len(PRIORITIES)
    for finding in sorted(published_rows(report, ()), key=order):
        status = finding['status']
        if status in ('resolved', 'withdrawn'):
            continue
        investigation = report.get('investigations', {}).get(finding['id'], {})
        detail = investigation.get('detail', '')
        sources = dict.fromkeys([*finding['sources'], *sites.get(finding['id'], [])])
        if detail or 'question' in investigation:
            sources.update(dict.fromkeys(investigation['sources']))
        locations = ', '.join(
            f"`{source}`" if source.startswith('base:') else f"[{source}]({quote(str(root / source), safe='/#')})"
            for source in sources
        )
        if report['role'] == 'naming':
            suffix = " I think there's a design smell here." if finding['smell'] else ''
            blocks.append(f"{finding['id']} · {locations}\n\n{finding['evidence']}{suffix}")
            continue
        text = public_observation(report, finding)
        if 'priority' in investigation:
            locations = f"{PRIORITIES[investigation['priority']]} · {locations}"
            text += f"\n\nWhy it matters ({investigation['basis']}): {investigation['impact']}"
        if status in ('risk', 'ambiguity'):
            label = 'Conditional risk' if status == 'risk' else 'Open question'
            locations = f'{label}: {locations}'
        if finding['id'] in report.get('principles', {}).get('architecture', []):
            architecture.append(finding['id'])
            text = 'Architecture: ' + text
        blocks.append(f"{finding['id']} · {locations}\n\n{text}")
    if architecture:
        blocks.append(
            f"Architecture challenge ({', '.join(architecture)}): Knowing what you know now, what "
            "would you keep, change or replace? Show me where the original system falls short. "
            "If both designs assume the same costly step, what evidence rules out doing without it? "
            "Challenge that premise before defending the machinery it creates."
        )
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


def check_read_citation(row, symbol, root, head):
    path, start = symbol['anchor'].rsplit('#L', 1)
    anchor = row.get('read_at')
    require(isinstance(anchor, str) and anchor in row['sources'] and anchor.startswith(path + '#L'),
            'cite the read inside this declaration')
    line = int(anchor.rsplit('#L', 1)[1])
    require(int(start) <= line <= symbol['end_line'], 'read outside declaration')
    expression = row.get('expression')
    source = read_source_lines(root, head, path)[line - 1].decode()
    require(isinstance(expression, str) and re.search(r'\w', expression) and expression.strip() == source.strip(),
            'quote the stored read at read_at')
    require(meaningful(row.get('no_caller')) or set(row['sources']) - {anchor, symbol['anchor']},
            'cite a caller separate from the read')


def check_investigation(rows, report, root, request):
    expected = {row['id']: row for row in report['audit'] if row.get('finding')}
    closures = {item['id']: item['status'] for item in report['findings']
                if item['status'] in ('resolved', 'withdrawn')}
    require(isinstance(rows, list), 'expected private naming evidence')
    smells = set()
    confirmed = set()
    symbols = {item['id']: item for item in request['inventory']['symbols']}
    for row in rows:
        if row['id'] in closures:
            require(closures.pop(row['id']) == row.get('status') and meaningful(row.get('evidence'))
                    and isinstance(row.get('sources'), list) and row['sources'], 'verify the naming closure')
            for source in row['sources']:
                check_reference(root, request, source)
            continue
        original = expected.pop(row['id'], None)
        require(original and type(row.get('smell')) is bool and meaningful(row.get('evidence')),
                'missing or duplicate investigation or invalid verdict')
        sources = row['sources']
        require(isinstance(sources, list) and original['anchor'] in sources, 'cite the flagged declaration')
        require(len(set(sources)) > 1 or meaningful(row.get('no_caller')), 'missing caller evidence')
        for source in sources:
            check_anchor(root, report['head'], source)
        if original['verdict'] == 'accessor':
            require(type(row.get('stored_read')) is bool, 'verify the possible accessor')
            if row['stored_read']:
                require(not row['smell'], 'a disputed read cannot clear an accessor')
                check_read_citation(row, symbols[row['id']], root, report['head'])
                confirmed.add(original['finding'])
        else:
            require('stored_read' not in row, 'a naming ambiguity cannot be cleared by source')
        if row['smell']:
            smells.add(original['finding'])
    require(not closures, f'unverified naming closures: {sorted(closures)}')
    require(not expected, f'uninvestigated names: {sorted(expected)}')
    # Never publish a provisional objection to an ordinary read. Keep prior IDs for rechecks.
    report['findings'] = [item for item in report['findings']
                          if item['id'] not in confirmed or item['id'] in request['prior']['naming']]
    for finding in report['findings']:
        if finding['id'] in confirmed:
            finding.update(status='resolved', evidence='The source confirms an ordinary stored value read.')
        finding['smell'] = finding['id'] in smells


@lru_cache(maxsize=32)
def read_source_lines(root, commit, path):
    return subprocess.check_output(['git', '--no-pager', 'show', f'{commit}:{path}'], cwd=root).splitlines()


def split_anchor(value):
    match = re.fullmatch(r'([^:#]+)#L([1-9]\d*)', value)
    require(match, f'invalid source: {value}')
    return match[1], int(match[2])


def check_anchor(root, commit, value):
    path, line = split_anchor(value)
    require(line <= len(read_source_lines(root, commit, path)), f'invalid source: {value}')


def check_reference(root, request, source):
    commit = request['base'] if source.startswith('base:') else request['head']
    check_anchor(root, commit, source.removeprefix('base:'))


PRINCIPLES = re.findall(r'^## ([a-z]+) — ',
    (Path(__file__).parent / 'references/design-principles.md').read_text(), re.M)


def check_necessity(report, request, root):
    assessment = report.get('necessity')
    for field in ('introduced', 'interface', 'counterargument', 'justification'):
        require(isinstance(assessment, dict) and meaningful(assessment.get(field)),
                f'answer necessity.{field} for this revision')
    sources = assessment.get('sources')
    require(isinstance(sources, list) and sources, 'cite current code in necessity.sources')
    for source in sources:
        check_anchor(root, request['head'], source)


def check_question(question, key):
    require(meaningful(question) and len(question) <= 300 and len(question.splitlines()) == 1
            and question.endswith('?') and question.count('?') == 1
            and re.match(r'^(Why|What|Which|Where|How|Who|When)\b', question)
            and not re.search(r'(?i)^why (?:not|don.t|can.t|wouldn.t)\b|\binstead of\b|'
                                                      r'^what (?:prevents|stops) (?:us from )?\w+ing\b', question),
            f'{key}: ask one direct question about the current design, not a proposed fix')
    observation(question[:-1], f'{key}.question')


def check_investigations(report, request, root):
    rows = report['investigations']
    findings = {item['id']: item for item in report['findings']}
    require(isinstance(rows, dict) and rows.keys() == findings.keys(), 'investigate every concern including closures')
    for key, row in rows.items():
        fields = {'sources', 'evidence'}
        if key in request.get('prior_architecture', []):
            fields.update(('removed', 'remaining'))
            require(meaningful(row.get('removed')) and meaningful(row.get('remaining')),
                    f'{key}: explain what changed and what the current callers still carry')
            require(isinstance(row.get('sources'), list) and any(
                isinstance(source, str) and not source.startswith('base:') for source in row['sources']),
                f'{key}: cite the current implementation')
        if findings[key]['status'] in ('resolved', 'withdrawn'):
            require(set(row) == fields, f'{key}: verify the closure')
        elif 'mistake' in row:
            fields.add('mistake')
        elif 'local_detail' in row:
            require(request.get('format') == 'paired' and key not in request['prior']['design']
                    and key not in report['principles']['architecture']
                    and meaningful(row['local_detail']),
                    f'{key}: explain why this new observation is only a local detail')
            fields.add('local_detail')
        else:
            if 'original' in request:
                fields.update(('priority', 'basis', 'impact'))
                require(row.get('priority') in PRIORITIES and meaningful(row.get('impact')),
                        f'{key}: classify the consequence and explain its importance')
                basis = row.get('basis')
                require(basis in ('preservation', 'safety', 'maintenance', 'clarification') or
                        quotes_request(basis, request['original']),
                        f'{key}: quote the original request or identify a preservation, safety or maintenance duty')
                require(row['priority'] != 'edge' or basis != 'safety' and
                        key not in report['principles']['architecture'],
                        f'{key}: investigate safety and architectural choices before deferring')
            if 'detail' in row:
                fields.add('detail')
            if request.get('format') == 'paired':
                if findings[key]['status'] in ('risk', 'ambiguity'):
                    require(meaningful(row.get('detail')), f'{key}: share the condition or uncertainty in detail')
                fields.add('question')
                check_question(row.get('question'), key)
                if key in request['prior']['design']:
                    fields.add('reply')
                    reply = row.get('reply')
                    require(meaningful(reply) and len(reply) <= 500 and len(reply.splitlines()) == 1,
                            f'{key}: answer the prior argument against the current code')
                    observation(reply, f'{key}.reply')
        require(set(row) == fields, f'{key}: invalid investigation; expected only {sorted(fields)}')
        require(meaningful(row['evidence']), f'{key}: missing investigation evidence')
        require(isinstance(row['sources'], list) and row['sources'], f'{key}: cite the investigation')
        for source in row['sources']:
            check_reference(root, request, source)

        if 'mistake' in row:
            mistake = row['mistake']
            require(isinstance(mistake, dict) and set(mistake) == {'premise', 'contradiction'}
                    and meaningful(mistake['premise']) and mistake['premise'] in findings[key]['evidence']
                    and meaningful(mistake['contradiction']) and mistake['contradiction'] != mistake['premise'],
                    f'{key}: quote the mistaken premise and explain the contradicting fact')
        if 'detail' in row:
            observation(row['detail'], f'{key}.detail')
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
        if request.get('format') in ('architecture', 'paired'):
            for field in ('loss', 'overhead'):
                require(meaningful(row.get(field)), f'incomplete concept: {field}')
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
    require(survey.get('context') == report.get('context'), 'keep the project constraints')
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
        if 'context' in report or request.get('format') in ('constraints', 'architecture', 'paired'):
            context = report.get('context')
            require(isinstance(context, dict) and meaningful(context.get('brief'))
                    and meaningful(context.get('tradeoff')), 'explain the requirement and trade-off')
            require(isinstance(context.get('sources'), list) and (context['sources']
                    or meaningful(context.get('search'))), 'cite project constraints or explain the search')
            if request.get('format') in ('architecture', 'paired'):
                require(meaningful(context.get('gap')), 'explain what the base lacked')
            for anchor in context['sources']:
                check_reference(root, request, anchor)

        extra = {'repair_coverage', 'context'}
        if not first_reading and (request.get('format') == 'paired' or 'necessity' in report):
            check_necessity(report, request, root)
            extra.add('necessity')
        require(set(report) - extra == {'role', 'base', 'head', 'path', 'before', 'after', 'findings', 'coverage', 'concepts', 'principles', 'investigations'},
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
        observation(finding['evidence'], f'{key}.evidence')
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
        links = Counter(row.get('finding') for row in report['audit'])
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
            pending = request.get('pending_reads', {}).get(str(row['id']))
            if pending:
                require(row.get('finding') == pending, 'verify the same possible accessor before closing it')
            if row['verdict'] == 'accessor':
                require(symbol['kind'] in ('function_item', 'function_signature_item', 'function_definition')
                        and row.get('finding') in disputed
                        and links[row['finding']] == 1,
                        'each possible accessor needs its own open finding')
            elif row['verdict'] == 'clear':
                if symbol['kind'].startswith('function_'):
                    require(not re.search(r'\b(?:accessor|getter)\b', answer), 'verify accessor claims against source')
                require(not row.get('finding'), 'clear row has a finding')
            else:
                require(row['verdict'] == 'ambiguity' and row['finding'] in disputed,
                        'disputed symbol needs an open finding')
        require(not symbols, f'missing inventory rows: {sorted(symbols)}')
    return sorted(ids)
