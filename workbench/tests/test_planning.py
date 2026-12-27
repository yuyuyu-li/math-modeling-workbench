"""Audit real fixture versions, dependencies, validation plans and decision-time information."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import planning

EXAMPLES = ROOT / 'examples/scenarios'
PLAN = 'workflow_control/plan.json'
DATA = 'inputs/raw/inventory.json'


@pytest.fixture
def case(tmp_path):
    for name in (PLAN, DATA):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(EXAMPLES / path.name, path)
    return json.loads((tmp_path / PLAN).read_text(encoding='utf-8'))


def check(tmp_path, case):
    (tmp_path / PLAN).write_bytes(json.dumps(case, ensure_ascii=False).encode('utf-8'))
    return planning.check_plan(tmp_path, PLAN)


def codes(out):
    assert out['status'] == 'FAIL'
    return {issue['code'] for issue in out['issues']}


@pytest.mark.parametrize('newline', [b'\n', b'\r\n'])
def test_raw_byte_versions_survive_platform_line_endings(tmp_path, case, newline):
    path = tmp_path / DATA
    path.write_bytes(path.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', newline))
    out = planning.check_plan(tmp_path, PLAN)
    assert out['status'] == 'CHECKS_PASS' and not out['issues']
    assert out['sha256'] == {name: sha256((tmp_path / name).read_bytes()).hexdigest() for name in (PLAN, DATA)}
    assert [t['id'] for t in out['tasks']] == ['Q1', 'Q2']
    assert all(t['status'] == 'PLANNED' for t in out['tasks'])
    assert out['tasks'][1]['metrics'] == ['service_order', 'service_cost']


def test_empty_missing_stale_and_recovery(tmp_path, case):
    path = tmp_path / DATA
    raw = path.read_bytes()
    path.unlink()
    report = check(tmp_path, case)
    assert codes(report) == {'MISSING_INPUT', 'BLOCKED_TASK', 'BLOCKED_INPUT'}
    assert DATA not in report['sha256']
    path.write_bytes(b'')
    assert {'EMPTY_INPUT', 'INVALID_DATA'} <= codes(check(tmp_path, case))
    path.write_bytes(raw.replace(b'2027', b'2026'))
    out = check(tmp_path, case)
    assert codes(out) == {'STALE_INPUT', 'BLOCKED_TASK', 'BLOCKED_INPUT'}
    assert out['issues'][0]['path'] == DATA
    assert out['issues'][0]['expected'] != out['issues'][0]['actual']
    assert all(t['status'] == 'BLOCKED' for t in out['tasks'])
    path.write_bytes(raw)
    assert check(tmp_path, case)['status'] == 'CHECKS_PASS'


def test_csv_header_record_shape_and_byte_digest(tmp_path, case):
    path = tmp_path / 'inputs/raw/source.csv'
    item = case['inputs'][0]
    item.update(path='inputs/raw/source.csv', required_fields=['time', 'sales'])
    item.pop('hash_mode')
    for raw, expected in [(b'time,sales\r\n1,42\r\n', None), (b'time,sales\n', 'INVALID_DATA'),
                          (b'time,sales\n1\n', 'INVALID_DATA'), (b'time,time\n1,2\n', 'INVALID_DATA'),
                          (b'time,count\n1,42\n', 'MISSING_FIELDS')]:
        path.write_bytes(raw)
        item['sha256'] = sha256(raw).hexdigest()
        out = check(tmp_path, case)
        if expected:
            assert expected in codes(out)
        else:
            assert out['status'] == 'CHECKS_PASS'
    path.write_bytes(raw.replace(b'\n', b'\r\n'))
    assert 'STALE_INPUT' in codes(check(tmp_path, case))


def test_declared_time_uses_real_offsets_and_dependency_propagation(tmp_path, case):
    item = case['inputs'][0]
    item['available_at'] = '2027-01-05T01:00:00Z'
    assert check(tmp_path, case)['status'] == 'CHECKS_PASS'
    item['available_at'] = '2027-01-05T01:00:01+00:00'
    case['tasks'][1]['inputs'] = []
    out = check(tmp_path, case)
    assert codes(out) == {'FUTURE_INPUT', 'BLOCKED_TASK'}
    assert out['issues'][0]['task'] == 'Q1'
    assert out['issues'][1]['dependency'] == 'Q1'


@pytest.mark.parametrize('change,expected', [
    ('forward', 'TASK_ORDER'), ('cycle', 'TASK_ORDER'), ('missing', 'UNKNOWN_TASK'),
    ('input', 'UNKNOWN_INPUT'), ('time', 'FUTURE_TASK'), ('alone', 'NO_EVIDENCE'),
    ('duplicate_route', 'IDENTICAL_ROUTES'),
])
def test_block_invalid_routes(tmp_path, case, change, expected):
    first, second = case['tasks']
    if change == 'forward':
        case['tasks'].reverse()
    if change == 'cycle':
        first['depends_on'] = ['Q2']
    if change == 'missing':
        second['depends_on'] = ['Q7']
    if change == 'input':
        second['inputs'] = ['sales']
    if change == 'time':
        first['decision_at'] = '2027-01-05T10:00:00+08:00'
    if change == 'alone':
        first['inputs'] = []
    if change == 'duplicate_route':
        first['candidate'] = first['baseline']
    assert expected in codes(check(tmp_path, case))


@pytest.mark.parametrize('change', ['naive_time', 'no_source', 'no_cleaning', 'bad_hash', 'escape', 'bad_mode',
                                    'duplicate_task', 'duplicate_metric', 'no_action', 'no_check', 'alias'])
def test_malformed_contracts_raise(tmp_path, case, change):
    item = case['inputs'][0]
    first, second = case['tasks']
    if change == 'naive_time':
        first['decision_at'] = '2027-01-01T09:00:00'
    if change == 'no_source':
        item['source'] = ''
    if change == 'no_cleaning':
        del item['cleaning']
    if change == 'bad_hash':
        item['sha256'] = 'x' * 64
    if change == 'escape':
        item['path'] = '../outside.csv'
    if change == 'bad_mode':
        item['hash_mode'] = 'ignore'
    if change == 'duplicate_task':
        second['id'] = first['id']
    if change == 'duplicate_metric':
        second['metrics'].append('best_order')
    if change == 'no_action':
        first['fallback']['action'] = ''
    if change == 'no_check':
        del second['validation']
    if change == 'alias':
        case['inputs'].append(dict(item, id='alias', path='./' + DATA))
    with pytest.raises(ValueError):
        check(tmp_path, case)


def test_detect_source_change_during_check(tmp_path, case, monkeypatch):
    monkeypatch.setattr(planning, 'digest', lambda _: '0' * 64)
    with pytest.raises(ValueError, match='Source changed during check'):
        check(tmp_path, case)


def test_plan_cli_from_nested_workspace_without_optional_packages(tmp_path):
    root = tmp_path / '备赛 practice'
    shutil.copytree(ROOT / 'profiles', root / 'workbench/profiles')
    cmd = [sys.executable, '-S', '-X', 'utf8', str(ROOT / 'manage.py'), '--workspace', str(root)]
    subprocess.run(cmd + ['init', 'plan-demo', '--contest', 'practice', '--year', '2027',
                          '--working-language', 'zh', '--submission-language', 'en', '--mode', 'practice'],
                   capture_output=True, check=True)
    project = root / 'projects/plan-demo'
    for name in (PLAN, DATA):
        shutil.copyfile(EXAMPLES / Path(name).name, project / name)

    def run(*options, expected=0):
        result = subprocess.run(cmd + ['plan-check', 'plan-demo', *options], cwd=project / 'paper/en',
                                capture_output=True, encoding='utf-8')
        assert result.returncode == expected, result.stdout + result.stderr
        return json.loads(result.stderr if expected == 2 else result.stdout)

    passed = run('--plan', PLAN)
    assert passed['status'] == 'CHECKS_PASS' and passed == run()
    (project / DATA).write_bytes(b'{}')
    assert {'MISSING_FIELDS', 'STALE_INPUT'} <= codes(run(expected=1))
    assert 'inside the project' in run('--plan', '../outside.json', expected=2)['error']
    assert (project / PLAN).read_bytes() == (EXAMPLES / 'plan.json').read_bytes()
