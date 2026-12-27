"""Bind registered result IDs to a plan, code, data, a figure and two paper sections."""
import csv
from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from experiments import digest, inside, number, text
from planning import check_plan
from solutions import fields, formatted, integer, unique_object


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique_object,
                      parse_float=Decimal, parse_constant=number)


def report(issues, checks, versions):
    return dict(status='FAIL' if issues else 'CHECKS_PASS', issues=issues, checks=checks,
                sha256=versions, full_compliance='NOT_VERIFIED',
                scope='Version and selected numerical checks only. No user code executed or source validity certified.')


def check_text(content, path, anchor, expected, rid, section, issues, checks, page=None):
    """Allow PDF line wraps, but require a unique anchor and an exact number/unit."""
    pattern = r'\s+'.join(re.escape(word) for word in anchor.split())
    matches = list(re.finditer(pattern, content))
    location = dict(path=path, metric=rid, section=section, expected=expected, anchor=anchor)
    if page is not None:
        location.update(page=page)
    if len(matches) != 1:
        issues.append(dict(code='ANCHOR_COUNT', found=len(matches), **location))
        return
    pos = matches[0].end()
    tail = content[pos:]
    location['line'] = content.count('\n', 0, pos) + 1
    pattern = r'\s+' + r'\s+'.join(re.escape(w) for w in expected.split())
    if not re.match(pattern + r'(?=$|[\s,;。；，、!?)\]]|\.(?![\dA-Za-z]))', tail):
        issues.append(dict(code='VALUE_OR_UNIT', found=' '.join(tail.split())[:50], **location))
    else:
        checks.append(location)


def check_evidence(base, conf, relative, freeze=False):
    """Freeze returns the versions to pin. Normal use requires an exact, closed set."""
    frozen = {} if freeze else read(inside(base, relative))
    if not freeze:
        fields(frozen, ['schema_version', 'spec', 'sha256'])
        if integer(frozen['schema_version'], 'schema_version') != 1 or not isinstance(frozen['sha256'], dict):
            raise ValueError('Expected a version 1 ledger with sha256')
    spec_path = relative if freeze else text(frozen['spec'], 'spec')
    original = inside(base, spec_path)
    spec_hash = digest(original)
    if not freeze and frozen['sha256'].get(spec_path) != spec_hash:
        return report([dict(code='STALE_SPEC', path=spec_path)], [], {})
    ledger = read(original)
    fields(ledger, ['schema_version', 'plan', 'command', 'environment', 'seed', 'parameters',
                    'code', 'table', 'figure', 'claims'])
    if integer(ledger['schema_version'], 'schema_version') != 1:
        raise ValueError('Expected evidence schema_version 1')
    text(ledger['command'], 'command')
    for key in ['parameters', 'environment', 'claims']:
        if not isinstance(ledger[key], dict) or not ledger[key]:
            raise ValueError(f'{key}: expected a nonempty object')
    if ledger['seed'] is not None:
        integer(ledger['seed'], 'seed')
    if not isinstance(ledger['code'], list) or not ledger['code']:
        raise ValueError('List the actual code files')
    plan = check_plan(base, ledger['plan'])
    issues = plan['issues']
    versions = dict(plan['sha256'])
    versions[spec_path] = spec_hash
    checks = []
    ids = {rid for task in plan['tasks'] for rid in task['metrics']}
    fields(ledger['claims'], ids)
    registry = conf['paths']['result_contract']
    manuscript = conf['manuscript']['authoritative_source']
    pdf = conf['deliverables'].get('solution')
    expected = frozen.get('sha256', {})
    required = [registry, manuscript, ledger['table'], ledger['figure'], *ledger['code']]
    if pdf:
        required.append(pdf)
    paths = [inside(base, name) for name in required]
    if len(paths) != len(set(paths)) or set(paths).intersection(inside(base, name) for name in versions):
        raise ValueError('Use distinct plan, input, code, table, figure, registry, manuscript and PDF paths')
    for name, path in zip(required, paths):
        if not path.is_file() or not path.stat().st_size:
            issues.append(dict(code='MISSING_ARTIFACT', path=name))
        else:
            versions[name] = digest(path)
    if issues:
        return report(issues, checks, versions)
    rows = read(inside(base, registry))['results']
    by_id = {r['id']: r for r in rows}
    if len(by_id) != len(rows):
        raise ValueError('Duplicate registered result ID')
    try:
        with inside(base, ledger['table']).open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f, strict=True)
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError('Missing or duplicate CSV column')
            table = list(reader)
            if any(None in row or None in row.values() for row in table):
                raise ValueError('Inconsistent CSV row length')
    except (csv.Error, ValueError) as exc:
        issues.append(dict(code='TABLE_READ', path=ledger['table'], detail=str(exc)))
        return report(issues, checks, versions)
    source = inside(base, manuscript)
    body = source.read_text(encoding='utf-8-sig')
    figure = inside(base, ledger['figure'])
    links = re.findall(r'!\[[^\]]*\]\(([^)]+)\)', body)
    if not any((source.parent / link).resolve() == figure and not Path(link).is_absolute() for link in links):
        issues.append(dict(code='FIGURE_LINK', path=manuscript, expected=ledger['figure']))
    try:
        if figure.suffix.lower() == '.svg':
            root = ET.parse(figure).getroot()
            if root.tag.split('}')[-1] != 'svg' or not len(root):
                raise ValueError('Expected an SVG with child elements')
        elif figure.suffix.lower() == '.png':
            if not figure.read_bytes().startswith(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'):
                raise ValueError('Expected a PNG header')
        else:
            raise ValueError('Expected an SVG or PNG')
    except (ValueError, ET.ParseError) as exc:
        issues.append(dict(code='FIGURE_FORMAT', path=ledger['figure'], detail=str(exc)))
    pages = []
    if pdf:
        try:
            import pdfplumber
            with pdfplumber.open(inside(base, pdf)) as doc:
                pages = [p.extract_text() or '' for p in doc.pages]
        except Exception as exc:
            issues.append(dict(code='PDF_READ', path=pdf, detail=str(exc)))
    seen = set()
    for rid in sorted(ids):
        spec = ledger['claims'][rid]
        fields(spec, ['places', 'row', 'column', 'summary', 'conclusion'])
        places = integer(spec['places'], 'places')
        row = integer(spec['row'], 'row')
        column = text(spec['column'], 'column')
        if not 0 <= places <= 12 or row < 1:
            raise ValueError(f'{rid}: use 0..12 places and a positive one-based CSV data row')
        item = by_id.get(rid)
        if not item or item.get('verification') not in ('PROVIDED', 'VERIFIED'):
            issues.append(dict(code='RESULT_UNAVAILABLE', metric=rid, path=registry))
            continue
        try:
            path = inside(base, item['source'])
            value = read(path)
            for key in item['source_key']:
                if isinstance(value, list):
                    if not re.fullmatch(r'0|[1-9][0-9]*', str(key)):
                        raise ValueError('Invalid array index')
                    key = int(key)
                value = value[key]
            actual = number(value)
            versions[item['source']] = digest(path)
            if versions[item['source']] != item['source_sha256'] or actual != number(item['value']):
                issues.append(dict(code='RESULT_STALE', metric=rid, path=item['source']))
            unit = text(item['unit'], 'unit')
            value_unit = formatted(Fraction(actual), places) + ' ' + unit
        except (OSError, KeyError, TypeError, ValueError, IndexError) as exc:
            issues.append(dict(code='RESULT_SOURCE', metric=rid, detail=str(exc)))
            continue
        try:
            matched = row <= len(table) and column in table[row-1] and number(table[row-1][column]) == actual
        except ValueError:
            matched = False
        if not matched:
            issues.append(dict(code='TABLE_VALUE', metric=rid, path=ledger['table'],
                               row=row, column=column, expected=str(actual)))
        for section in ['summary', 'conclusion']:
            loc = spec[section]
            fields(loc, ['anchor', 'page'])
            anchor = text(loc['anchor'], 'anchor')
            page = integer(loc['page'], 'page')
            if anchor in seen or page < 1:
                raise ValueError(f'{rid}: use unique anchors and positive page numbers')
            seen.add(anchor)
            check_text(body, manuscript, anchor, value_unit, rid, section, issues, checks)
            if pdf and page > len(pages):
                issues.append(dict(code='MISSING_PAGE', metric=rid, path=pdf, page=page))
            elif pdf:
                check_text(pages[page-1], pdf, anchor, value_unit, rid, section, issues, checks, page)
    if not freeze:
        for key in sorted(set(versions) | set(expected)):
            if versions.get(key) != expected.get(key) or key not in versions:
                issues.append(dict(code='STALE_ARTIFACT', path=key, expected=expected.get(key),
                                   actual=versions.get(key)))
    for key, version in versions.items():
        if digest(inside(base, key)) != version:
            issues.append(dict(code='CHANGED_DURING_CHECK', path=key))
    return report(issues, checks, versions)


def freeze_evidence(base, conf, relative, output):
    """Keep the specification intact. Refuse to replace a previous ledger."""
    target = inside(base, output)
    if target.suffix != '.json' or target.exists():
        raise ValueError('Choose a new project-relative .json ledger path')
    source = inside(base, relative)
    version = digest(source)
    result = check_evidence(base, conf, relative, freeze=True)
    if result['issues']:
        return result
    if digest(source) != version:
        raise ValueError('Evidence specification changed during check')
    ledger = dict(schema_version=1, spec=relative, sha256=result['sha256'])
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(ledger, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')
    return dict(result, ledger=output, ledger_sha256=digest(target))
