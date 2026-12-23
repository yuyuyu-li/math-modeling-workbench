"""Synthetic numerical and paper checks, including the published walkthroughs."""
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'workbench'))
from solutions import check_solution

GUIDE = ROOT / 'skills/modeling-workbench/references/solution-check.md'
CONF = {'manuscript': {'authoritative_source': 'draft.md'}}


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')


def example(root, index=0):
    guide = GUIDE.read_text(encoding='utf-8')
    sections = guide.split('## ')[1:]
    section = sections[index]
    spec = json.loads(re.search(r'```json\n(.*?)\n```', section, re.S).group(1))
    for path, data in re.findall(r'\| `([^`]+\.json)` \| `([^`]+)` \|', section):
        write(root / path, json.loads(data))
    if index == 1:
        spec.update(json.loads(re.search(r'```json\n(.*?)\n```', sections[2], re.S).group(1)))
        (root / 'draft.md').write_text('合成练习\n测试集 MAE 为 0.50 kg。', encoding='utf-8')
    return spec


def run(root, spec, lang='zh'):
    write(root / 'contract.json', spec)
    return check_solution(root, 'contract.json', CONF, lang)


def test_integer_example_finds_witness_and_distinguishes_improvement(tmp_path):
    spec = example(tmp_path)
    out = run(tmp_path, spec)
    assert out['status'] == 'CHECKS_PASS' and out['comparison'] == 'BETTER'
    assert out['details']['optimality'] == 'BETTER_POINT_FOUND'
    assert out['details']['optimal_point'] == {'x': 1, 'y': 2}
    assert out['details']['plans']['candidate']['slack']['hours'] == '1'
    assert out['metrics'] == dict(candidate='11.000000', baseline='9.000000', gain='2.000000',
                                  gap='2.000000', optimum='13.000000')
    assert out['paper']['status'] == 'NOT_REQUESTED'
    write(tmp_path / spec['candidate'], out['details']['optimal_point'])
    assert run(tmp_path, spec)['details']['optimality'] == 'OPTIMAL_IN_MODEL'


def test_min_and_exact_tie_with_equality_and_lower_bound(tmp_path):
    spec = example(tmp_path)
    spec.update(direction='min', objective={'x': '0.10', 'y': '0.1'}, constraints=[
        dict(id='balance', coefficients={'x': 1, 'y': 1}, op='=', rhs=3),
        dict(id='min', coefficients={'x': 1}, op='>=', rhs=2)])
    out = run(tmp_path, spec)
    assert out['comparison'] == 'TIED' and out['details']['feasible_points'] == 2
    assert out['metrics']['optimum'] == '0.300000'
    spec['objective']['y'] = '0.10000000000000001'
    out = run(tmp_path, spec)
    assert out['comparison'] == 'WORSE' and out['details']['optimality'] == 'BETTER_POINT_FOUND'


@pytest.mark.parametrize('label,x,y,code', [
    ('baseline', 1.1, 0, 'VARIABLE_DOMAIN'), ('candidate', -1, 1, 'VARIABLE_DOMAIN'),
    ('candidate', 3, 1, 'CONSTRAINT'), ('baseline', 4, 3, 'CONSTRAINT')])
def test_invalid_plans_never_compared(tmp_path, label, x, y, code):
    spec = example(tmp_path)
    write(tmp_path / spec[label], dict(x=x, y=y))
    out = run(tmp_path, spec)
    assert out['status'] == 'FAIL' and out['summary'] is None and out['comparison'] == 'UNAVAILABLE'
    assert any(i['code'] == code and i['plan'] == label for i in out['issues'])
    assert 'gain' not in out['metrics']


def test_search_budget_and_infeasibility(tmp_path):
    spec = example(tmp_path)
    spec['bounds']['x'][1] = 10**30
    out = run(tmp_path, spec)
    assert out['details']['optimality'] == 'UNVERIFIED_LIMIT' and 'gap' not in out['metrics']
    spec['bounds']['x'][1] = 10
    spec['constraints'][0]['rhs'] = -1
    out = run(tmp_path, spec)
    assert out['details']['optimality'] == 'NO_FEASIBLE_POINT' and out['status'] == 'FAIL'


def test_forecast_example_by_id_and_authority(tmp_path):
    spec = example(tmp_path, 1)
    out = run(tmp_path, spec, 'en')
    assert out['paper']['status'] == 'MATCHED' and out['paper']['checks'][0]['line'] == 2
    assert out['metrics']['candidate_mae'] == '0.500000' and out['metrics']['candidate_rmse'] == '0.707107'
    assert out['metrics']['mae_gain'] == '1.500000' and out['details']['candidate_worst_id'] == 'd'
    assert out['comparison'] == 'BETTER' and out['details']['time_check'] == 'PASS'
    assert out['metrics'] == run(tmp_path, spec)['metrics']
    assert out['sha256']['draft.md'] == sha256((tmp_path / 'draft.md').read_bytes()).hexdigest()


@pytest.mark.parametrize('name,data,code', [
    ('train_ids', ['b', 'c'], 'TRAIN_TEST_OVERLAP'),
    ('time_index', dict(a=1, b=3, c=3, d=4), 'TIME_ORDER'),
    ('candidate', dict(c=0, e=2), 'SAMPLE_MISMATCH'),
    ('baseline', dict(c=10), 'SAMPLE_MISMATCH')])
def test_split_failure_suppresses_metrics(tmp_path, name, data, code):
    spec = example(tmp_path, 1)
    write(tmp_path / spec[name], data)
    out = run(tmp_path, spec)
    assert out['status'] == 'FAIL' and code in {i['code'] for i in out['issues']}
    if code == 'TRAIN_TEST_OVERLAP':
        assert {'code': 'TIME_ID_MISMATCH', 'extra': ['a'], 'missing': []} in out['issues']
    assert out['metrics'] == {} and out['paper']['status'] == 'FAIL' and out['summary'] is None


@pytest.mark.parametrize('draft,code', [
    ('测试集 MAE 为 0.50 kg/m。', 'PAPER_VALUE_OR_UNIT'),
    ('测试集 MAE 为 0.50 kg2。', 'PAPER_VALUE_OR_UNIT'),
    ('测试集 MAE 为 0.51 kg。', 'PAPER_VALUE_OR_UNIT'),
    ('测试集 MAE 为 0.5 kg。', 'PAPER_VALUE_OR_UNIT'),
    ('测试集 MAE 为 0.50 kg。测试集 MAE 为 0.50 kg。', 'ANCHOR_AMBIGUOUS'),
    ('MAE 0.50 kg', 'ANCHOR_MISSING')])
def test_wrong_or_ambiguous_paper_claims(tmp_path, draft, code):
    spec = example(tmp_path, 1)
    (tmp_path / 'draft.md').write_text(draft, encoding='utf-8')
    out = run(tmp_path, spec)
    assert out['paper']['status'] == 'FAIL' and out['issues'][0]['code'] == code and out['summary'] is None


def test_exact_rmse_rounding_and_zero_baseline(tmp_path):
    spec = example(tmp_path, 1)
    del spec['time_index']
    write(tmp_path / spec['truth'], {'z': 0})
    write(tmp_path / spec['candidate'], {'z': -1.005})
    write(tmp_path / spec['baseline'], {'z': 0})
    spec['claims'][0].update(anchor='RMSE', metric='candidate_rmse')
    (tmp_path / 'draft.md').write_text('RMSE 1.01 kg.', encoding='utf-8')
    out = run(tmp_path, spec)
    assert out['status'] == 'CHECKS_PASS' and out['comparison'] == 'WORSE'
    assert out['details']['time_check'] == 'NOT_REQUESTED'


def test_optimal_claim_requires_a_verified_optimum(tmp_path):
    spec = example(tmp_path)
    spec['claims'] = [dict(metric='optimum', anchor='最大收益为', places=0)]
    draft = tmp_path / 'draft.md'
    draft.write_text('最大收益为 11 元。', encoding='utf-8')
    out = run(tmp_path, spec)
    assert out['status'] == 'FAIL' and out['issues'][0]['expected'] == '13 元'
    draft.write_text('最大收益为 13 元。', encoding='utf-8')
    assert run(tmp_path, spec)['paper']['status'] == 'MATCHED'
    spec['bounds']['y'][1] = 100_000
    out = run(tmp_path, spec)
    assert out['status'] == 'FAIL' and out['issues'][0]['code'] == 'METRIC_UNAVAILABLE'


@pytest.mark.parametrize('raw', ['{"x":1,"x":2,"y":1}', '{"x":NaN,"y":1}', '{"x":true,"y":1}',
                                 '{"z":2,"y":1}', '{"x":1e999999,"y":0}'])
def test_reject_ambiguous_and_invalid_sources(tmp_path, raw):
    spec = example(tmp_path)
    (tmp_path / spec['candidate']).write_text(raw, encoding='utf-8')
    with pytest.raises(ValueError):
        run(tmp_path, spec)


def test_pinning_and_paths(tmp_path):
    spec = example(tmp_path)
    name = spec['candidate']
    spec['candidate'] = {'path': name, 'sha256': run(tmp_path, spec)['sha256'][name]}
    assert run(tmp_path, spec)['status'] == 'CHECKS_PASS'
    write(tmp_path / name, dict(x=0, y=1))
    with pytest.raises(ValueError, match='STALE'):
        run(tmp_path, spec)
    for path in ['../outside.json', spec['baseline']]:
        spec['candidate'] = path
        with pytest.raises(ValueError):
            run(tmp_path, spec)


def test_cli_from_nested_project_exit_codes_and_readonly(tmp_path):
    shutil.copytree(ROOT/'workbench/profiles', tmp_path/'workbench/profiles')
    cmd = [sys.executable, '-X', 'utf8', str(ROOT/'workbench/manage.py'), '--workspace', str(tmp_path)]
    subprocess.run(cmd + ['init', 'demo', '--contest', 'practice', '--year', '2026'], check=True, cwd=tmp_path)
    project = tmp_path/'projects/demo'
    spec = example(project, 1)
    conf = json.loads((project/'project.json').read_text(encoding='utf-8-sig'))
    conf['manuscript'].update(CONF['manuscript'])
    write(project/'project.json', conf)
    path = 'workflow_control/solution.json'
    write(project/path, spec)
    cmd += ['solution-check', 'demo', '--contract', path, '--report-language', 'en']
    for expected in (0, 1, 2):
        if expected == 1:
            (project/'draft.md').write_text('stale', encoding='utf-8')
        if expected == 2:
            write(project/path, dict(spec, misspelling=True))
        def snapshot():
            return {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
        before = snapshot()
        proc = subprocess.run(cmd, cwd=project/'results', encoding='utf-8', capture_output=True)
        assert proc.returncode == expected, proc.stdout + proc.stderr
        report = json.loads(proc.stderr if expected == 2 else proc.stdout)
        if expected == 0:
            assert report['project']['id'] == 'demo' and report['summary'].startswith('On the 2')
        assert snapshot() == before
