# /// script
# requires-python = ">=3.10"
# dependencies = ["tree-sitter==0.25.2", "tree-sitter-rust==0.24.2", "tree-sitter-python==0.25.0"]
# ///
"""Compare named declarations in two Git trees, not added lines in a diff."""
from collections import Counter
import re
import json
from pathlib import Path
import subprocess
import sys

from tree_sitter import Language, Parser
import tree_sitter_python
import tree_sitter_rust

PARSERS = {'.rs': Parser(Language(tree_sitter_rust.language())),
           '.py': Parser(Language(tree_sitter_python.language()))}
KINDS = {'function_item', 'function_signature_item', 'struct_item', 'enum_item',
         'trait_item', 'union_item', 'type_item', 'associated_type', 'class_definition',
         'function_definition', 'type_alias_statement'}


def tokens(node):
    if node.type in ('line_comment', 'block_comment', 'comment'):
        return
    if not node.child_count:
        yield node.text.decode()
    for child in node.children:
        yield from tokens(child)


def declarations(path, source):
    tree = PARSERS[Path(path).suffix].parse(source)
    if tree.root_node.has_error:
        raise ValueError(f'{path}: syntax unsupported or invalid; cannot certify inventory')

    def visit(node, owners):
        kind = node.type
        name = node.child_by_field_name('name')
        if kind == 'type_alias_statement':
            name = node.named_children[0]
        if kind == 'assignment':
            annotation = node.child_by_field_name('type')
            if annotation and annotation.text.split(b'.')[-1] == b'TypeAlias':
                name = node.child_by_field_name('left')
                kind = 'type_alias_statement'
        if kind in KINDS or kind in ('impl_item', 'mod_item'):
            body = node.child_by_field_name('body')
            if kind == 'struct_item' and body and body.type == 'ordered_field_declaration_list':
                body = None
            signature = tuple(token for child in node.children if child != body for token in tokens(child))
            label = name.text.decode() if name else ' '.join(signature)
            owners = (*owners, label)
            if kind in KINDS:
                yield (kind, owners, signature), name.start_point.row + 1, node.start_point.row + 1, node.end_point.row + 1
        for child in node.named_children:
            yield from visit(child, owners)

    yield from visit(tree.root_node, ())


def inventory(root, base, head):
    def git(*args):
        return subprocess.check_output(['git', '--no-pager', *args], cwd=root)

    changes = iter(git('diff', '--name-status', '-z', '-M', base, head).decode().split('\0'))
    rows, skipped, coverage = [], [], []
    for status in changes:
        if not status:
            break
        old = next(changes)
        path = next(changes) if status.startswith('R') else old
        def parse(commit, name):
            if Path(name).suffix not in PARSERS or not git('ls-tree', commit, '--', name).startswith(b'100'):
                if name not in skipped:
                    skipped.append(name)
                return []
            return list(declarations(name, git('show', f'{commit}:{name}')))

        before = [] if status == 'A' else parse(base, old)
        after = [] if status == 'D' else parse(head, path)
        patch = git('diff', '--no-color', '--no-ext-diff', '--no-textconv', '-U0', '-M', base, head, '--', old, path)
        units = {}
        for side, name, items, offset in [('before', old, before, 0), ('after', path, after, 2)]:
            lines = set()
            for hunk in re.findall(rb'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', patch, re.M):
                start = int(hunk[offset])
                lines.update(range(start, start + int(hunk[offset+1] or 1)))
            occurrences = Counter()
            for (kind, owners, _), line, start, end in items:
                occurrences[kind, owners] += 1
                if not any(start <= number <= end for number in lines):
                    continue
                key = (kind, owners, occurrences[kind, owners])
                unit = units.setdefault(key, {'operation': '::'.join(owners), 'kind': kind})
                unit[side] = f'{name}#L{line}'
            # Keep non-declaration edits visible, including config, imports and macros.
            for _, _, start, end in items:
                if lines:
                    lines = {n for n in lines if not start <= n <= end}
            if lines:
                units.setdefault('file', {'operation': 'file scope'})[side] = f'{name}#L{min(lines)}'
        if not units:
            units['file'] = {'operation': 'file change', 'file': path}
        for unit in units.values():
            coverage.append(dict(id=len(coverage) + 1, **unit))
        prior = Counter(key for key, *_ in before)
        for key, line, _, end in after:
            if prior[key]:
                prior[key] -= 1
                continue
            kind, owners, _ = key
            row = {'id': len(rows) + 1, 'symbol': '::'.join(owners), 'kind': kind,
                   'anchor': f'{path}#L{line}', 'end_line': end}

            rows.append(row)
    return {'symbols': rows, 'coverage': coverage, 'unparsed': skipped,
            'limits': 'Only explicit Rust and Python declarations. No macro expansion, generated or dynamic names. Inspect other files manually.'}


if __name__ == '__main__':
    print(json.dumps(inventory(*sys.argv[1:]), indent=2))
