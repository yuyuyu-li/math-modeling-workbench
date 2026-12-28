"""Read-only input provenance and decision-time checks before a modeling run."""
import csv
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re

from experiments import digest, inside, number, text
from solutions import fields, integer, unique_object


def _ids(values, field, allow_empty=False):
    if not isinstance(values, list) or (not values and not allow_empty):
        raise ValueError(f'{field}: expected an array of identifiers')
    for name in values:
        if text(name, field).strip() != name:
            raise ValueError(f'{field}: whitespace around identifier')
    if len(values) != len(set(values)):
        raise ValueError(f'{field}: repeated identifier')
    return values


def _entries(items, name, required, optional=()):
    if not isinstance(items, list) or not items:
        raise ValueError(f'{name}: expected a nonempty array')
    result = {}
    for i, item in enumerate(items):
        try:
            fields(item, ['id', *required], optional)
            key = text(item['id'], 'id')
            if key != key.strip() or key in result:
                raise ValueError(f'Invalid or repeated id {key!r}')
        except ValueError as exc:
            raise ValueError(f'{name}[{i}]: {exc}') from exc
        result[key] = item
    return result


def _time(value, field):
    value = text(value, field)
    if value.endswith('Z'):
        value = value[:-1] + '+00:00'  # Python 3.9
    try:
        stamp = datetime.fromisoformat(value)
        if stamp.tzinfo is None:
            raise ValueError
        return stamp
    except ValueError as exc:
        raise ValueError(f'{field}: use an ISO 8601 date and time with UTC offset') from exc


def _json(raw):
    return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique_object, parse_float=Decimal, parse_constant=number)


def _columns(path, raw):
    """Only check declared fields. Domain constraints stay with the task-specific solver."""
    suffix = path.suffix.lower()
    if suffix == '.json':
        obj = _json(raw)
        if not isinstance(obj, dict):
            raise ValueError('Expected a JSON object')
        return set(obj)
    reader = csv.reader(StringIO(raw.decode('utf-8-sig'), newline=''), strict=True)
    header = next(reader, [])
    _ids(header, 'CSV header')
    for row in reader:
        if len(row) != len(header):
            raise ValueError(f'CSV line {reader.line_num}: expected {len(header)} columns')
    if reader.line_num < 2:
        raise ValueError('No CSV data rows')
    return set(header)


def _check_input(item, path, raw, issues):
    mode = item.get('hash_mode', 'bytes')
    location = dict(input=item['id'], path=item['path'])
    if not raw:
        issues.append(dict(code='EMPTY_INPUT', **location))
    try:
        version = raw
        if mode == 'utf8-lf':
            raw.decode('utf-8')  # Reject binary data in text mode.
            version = raw.replace(b'\r\n', b'\n')
        actual = sha256(version).hexdigest()
        if actual != item['sha256'].lower():
            issues.append(dict(code='STALE_INPUT', expected=item['sha256'], actual=actual,
                               hash_mode=mode, **location))
        if 'required_fields' in item:
            missing = sorted(set(item['required_fields']) - _columns(path, raw))
            if missing:
                issues.append(dict(code='MISSING_FIELDS', fields=missing, **location))
    except (ValueError, csv.Error) as exc:
        issues.append(dict(code='INVALID_DATA', detail=str(exc), **location))


def check_plan(base: Path, relative: str) -> dict:
    base = Path(base).resolve()
    path = inside(base, relative)
    raw = path.read_bytes()
    plan = _json(raw)
    fields(plan, ['schema_version', 'inputs', 'tasks'])
    if integer(plan['schema_version'], 'schema_version') != 1:
        raise ValueError('Expected plan schema version 1')
    inputs = _entries(plan['inputs'], 'inputs', ['path', 'source', 'cleaning', 'available_at', 'sha256'],
                      ['hash_mode', 'required_fields'])
    tasks = _entries(plan['tasks'], 'tasks', ['question', 'inputs', 'depends_on', 'decision_at', 'constraints',
                                             'baseline', 'candidate', 'rationale', 'validation', 'fallback', 'metrics'])
    versions = {path: sha256(raw).hexdigest()}
    seen = {path}
    issues, results = [], []
    availability, decisions = {}, {}
    blocked_inputs, blocked_tasks = set(), set()
    for key, item in inputs.items():
        before = len(issues)
        source = inside(base, item['path'])
        if source in seen:
            raise ValueError(f'inputs.{key}: repeated file {item["path"]}')
        seen.add(source)
        for attr in ('source', 'cleaning'):
            text(item[attr], f'inputs.{key}.{attr}')
        availability[key] = _time(item['available_at'], f'inputs.{key}.available_at')
        if not re.fullmatch(r'[a-fA-F0-9]{64}', text(item['sha256'], f'inputs.{key}.sha256')):
            raise ValueError(f'inputs.{key}.sha256: expected 64 hexadecimal characters')
        if item.get('hash_mode', 'bytes') not in ('bytes', 'utf8-lf'):
            raise ValueError(f'inputs.{key}.hash_mode: expected bytes or utf8-lf')
        if 'required_fields' in item:
            _ids(item['required_fields'], f'inputs.{key}.required_fields')
            if source.suffix.lower() not in ('.csv', '.json'):
                raise ValueError(f'inputs.{key}.required_fields: only for CSV and JSON')
        if not source.is_file():
            issues.append(dict(code='MISSING_INPUT', input=key, path=item['path']))
        else:
            raw = source.read_bytes()
            versions[source] = sha256(raw).hexdigest()
            _check_input(item, source, raw, issues)
        if len(issues) > before:
            blocked_inputs.add(key)

    owners = {}
    for key, task in tasks.items():
        before = len(issues)
        for field in ('question', 'constraints', 'baseline', 'candidate', 'rationale', 'validation'):
            text(task[field], f'tasks.{key}.{field}')
        try:
            fields(task['fallback'], ['trigger', 'action'])
        except ValueError as exc:
            raise ValueError(f'tasks.{key}.fallback: {exc}') from exc
        for field in ('trigger', 'action'):
            text(task['fallback'][field], f'tasks.{key}.fallback.{field}')
        if task['baseline'].strip().casefold() == task['candidate'].strip().casefold():
            issues.append(dict(code='IDENTICAL_ROUTES', task=key))
        decision = _time(task['decision_at'], f'tasks.{key}.decision_at')
        for ref in _ids(task['inputs'], f'tasks.{key}.inputs', allow_empty=True):
            if ref not in inputs:
                issues.append(dict(code='UNKNOWN_INPUT', task=key, input=ref))
            elif ref in blocked_inputs:
                issues.append(dict(code='BLOCKED_INPUT', task=key, input=ref))
            elif availability[ref] > decision:
                issues.append(dict(code='FUTURE_INPUT', task=key, input=ref,
                                   available_at=inputs[ref]['available_at'], decision_at=task['decision_at']))
        for prev in _ids(task['depends_on'], f'tasks.{key}.depends_on', allow_empty=True):
            if prev not in decisions:
                issues.append(dict(code='TASK_ORDER' if prev in tasks else 'UNKNOWN_TASK', task=key, dependency=prev))
            elif prev in blocked_tasks:
                issues.append(dict(code='BLOCKED_TASK', task=key, dependency=prev))
            elif decisions[prev] > decision:
                issues.append(dict(code='FUTURE_TASK', task=key, dependency=prev))
        if not task['inputs'] and not task['depends_on']:
            issues.append(dict(code='NO_EVIDENCE', task=key))
        for metric in _ids(task['metrics'], f'tasks.{key}.metrics'):
            if metric in owners:
                raise ValueError(f'Conflicting metric {metric} in {owners[metric]} and {key}')
            owners[metric] = key
        decisions[key] = decision
        if len(issues) > before:
            blocked_tasks.add(key)
        results.append(dict(id=key, metrics=task['metrics'], status='BLOCKED' if key in blocked_tasks else 'PLANNED'))
    for source, version in versions.items():
        if digest(source) != version:
            raise ValueError('Source changed during check: ' + str(source.relative_to(base)))
    return dict(status='FAIL' if issues else 'CHECKS_PASS', issues=issues, tasks=results,
                sha256={p.relative_to(base).as_posix(): h for p, h in versions.items()},
                scope='只核对计划、输入版本和声明的可用时点。未执行清洗、求解或验证数据来源与实际无泄漏。')
