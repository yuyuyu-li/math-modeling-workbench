"""Numerical checks, false optimality claims and CLI walks on self-authored instances."""
from fractions import Fraction
from importlib.util import find_spec
import json
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import operations
from solutions import check_solution

EXAMPLES = ROOT / 'examples' / 'operations'
CONF = {'manuscript': {'authoritative_source': 'paper.md'}}
scipy = pytest.mark.skipif(find_spec('scipy') is None, reason='SciPy optional')


def fixture(root, name='lp'):
    shutil.copytree(EXAMPLES, root / 'operations')
    return json.loads((root / 'operations' / (name + '.json')).read_text(encoding='utf-8'))


def check(root, spec, baseline=None):
    if baseline is not None:
        (root / spec['baseline']).write_text(json.dumps(baseline), encoding='utf-8')
    (root / 'spec.json').write_text(json.dumps(spec), encoding='utf-8')
    return check_solution(root, 'spec.json', CONF)


@scipy
@pytest.mark.parametrize('model,base,candidate,upper,lower', [
    ('lp', 10, 11.5, 11.5, 11.5),
    ('milp', 10, 11, 11.5, 11),
    ('flow', 40, 30, 30, 30),
])
def test_worked_examples_via_cli(tmp_path, model, base, candidate, upper, lower):
    shutil.copytree(ROOT / 'profiles', tmp_path / 'workbench/profiles')
    cmd = [sys.executable, '-X', 'utf8', str(ROOT / 'manage.py'), '--workspace', str(tmp_path)]
    subprocess.run(cmd + ['init', 'demo', '--contest', 'practice', '--year', '2027', '--mode', 'practice'],
                   check=True, capture_output=True)
    project = tmp_path / 'projects/demo'
    fixture(project, model)
    proc = subprocess.run(cmd + ['solution-check', 'demo', '--contract', f'operations/{model}.json',
                                 '--report-language', 'en'], cwd=project, capture_output=True, encoding='utf-8')
    assert proc.returncode == 0, proc.stdout + proc.stderr
    out = json.loads(proc.stdout)
    assert out['status'] == 'CHECKS_PASS' and out['comparison'] == 'BETTER'
    assert 'Solver status' in out['summary'] and len(out['sha256']) == 2
    m = out['metrics']
    assert float(m['candidate']) == candidate and float(m['baseline']) == base
    assert float(m['gain']) == abs(candidate - base)
    assert float(m['upper_bound']) == upper and float(m['lower_bound']) == lower
    assert float(m['gap']) == upper - lower
    d = out['details']
    assert d['solver']['status'] == 'SOLVER_OPTIMAL'
    assert d['plans']['candidate']['exact_feasible']
    if model == 'milp':
        assert d['optimality'] == 'FEASIBLE_ONLY' and 'optimum' not in m
        assert d['solver']['reported_bound'] == 11 and d['certificate']['gap'] == '1/2'
    else:
        assert d['optimality'] == 'OPTIMAL_IN_MODEL' and m['optimum'] == m['candidate']
        assert 'reported_bound' not in d['solver']
    if model == 'flow':
        assert d['plans']['candidate']['violations'] == {'plant': '0', 'hub': '0', 'store': '0'}
        assert {k: float(x) for k, x in d['candidate'].items()} == {'direct': 3, 'in': 5, 'out': 5}


@scipy
def test_claim_cannot_promote_unproven_milp(tmp_path):
    spec = fixture(tmp_path, 'milp')
    spec['node_limit'] = 100
    (tmp_path / 'paper.md').write_text('Maximum 11 USD.', encoding='utf-8')
    spec['claims'] = [dict(metric='optimum', anchor='Maximum', places=0)]
    out = check(tmp_path, spec)
    assert out['details']['solver']['node_limit'] == 100
    assert out['paper']['status'] == 'FAIL' and out['issues'][0]['code'] == 'METRIC_UNAVAILABLE'
    assert out['summary'] is None


@scipy
def test_real_infeasibility_and_bad_baseline(tmp_path):
    spec = fixture(tmp_path)
    spec['constraints'][0]['rhs'] = -1
    out = check(tmp_path, spec)
    assert out['details']['solver']['status'] == 'INFEASIBLE'
    assert {i['code'] for i in out['issues']} == {'SOLVER_FAILURE', 'CONSTRAINT'}
    assert out['status'] == 'FAIL' and out['comparison'] == 'UNAVAILABLE'
    assert not {'candidate', 'baseline', 'optimum', 'gap'}.intersection(out['metrics'])


@scipy
def test_min_with_reversed_inequality_and_negative_cost(tmp_path):
    spec = fixture(tmp_path)
    spec.update(direction='min', objective={'standard': 2, 'premium': -1},
                constraints=[dict(id='min', coefficients={'standard': 1}, op='>=', rhs=1)])
    out = check(tmp_path, spec)
    assert out['metrics']['optimum'] == '-3.000000'
    assert Fraction(out['details']['certificate']['multipliers']['min']) <= 0


@scipy
def test_flow_baseline_capacity_and_balance_reported_by_id(tmp_path):
    out = check(tmp_path, fixture(tmp_path, 'flow'), {'direct': 2, 'in': 5, 'out': 6})
    assert out['comparison'] == 'UNAVAILABLE' and 'gain' not in out['metrics']
    assert any(i.get('variable') == 'out' for i in out['issues'])
    assert {i['row'] for i in out['issues'] if i['code'] == 'FLOW_BALANCE'} == {'plant', 'hub'}


@pytest.mark.parametrize('change', ['bad_node', 'duplicate_arc', 'unbalanced', 'negative_capacity'])
def test_bad_flow_inputs(tmp_path, change):
    spec = fixture(tmp_path, 'flow')
    if change == 'bad_node':
        spec['arcs'][0]['to'] = 'absent'
    if change == 'duplicate_arc':
        spec['arcs'][1]['id'] = 'direct'
    if change == 'unbalanced':
        spec['balances']['plant'] = 7
    if change == 'negative_capacity':
        spec['arcs'][1]['capacity'] = -1
    with pytest.raises(ValueError, match='arc|balances'):
        check(tmp_path, spec)


def fake_solver(monkeypatch, x, fun, status=1, bound=None):
    result = SimpleNamespace(x=x, fun=fun, status=status, message='test fixture', mip_dual_bound=bound)
    monkeypatch.setattr(operations, 'run_highs', lambda *args: (result, SimpleNamespace(status=1), {}))


def test_limit_with_incumbent_preserves_better_baseline(tmp_path, monkeypatch):
    fake_solver(monkeypatch, [1, 1], -5, bound=-15)
    out = check(tmp_path, fixture(tmp_path, 'milp'))
    assert out['status'] == 'CHECKS_PASS' and out['comparison'] == 'WORSE'
    assert out['details']['solver']['status'] == 'LIMIT'
    assert out['details']['optimality'] == 'FEASIBLE_ONLY'
    assert out['metrics']['candidate'] == '5.000000' and out['metrics']['lower_bound'] == '10.000000'
    assert out['details']['solver']['reported_bound'] == 15
    assert out['metrics']['upper_bound'] == '25.000000'  # Independent box bound.


@pytest.mark.parametrize('x,fun,bound,issue', [
    (None, None, None, 'NO_INCUMBENT'),
    ([2, float('nan')], -11, None, 'NO_INCUMBENT'),
    ([2.01, 1], -8.03, None, 'VARIABLE_DOMAIN'),
    ([3, 4], -17, None, 'CONSTRAINT'),
    ([2, 2.5], -10, None, 'OBJECTIVE_MISMATCH'),
    ([2, 2.5], -11, -10.5, 'BOUND_CONFLICT'),
])
def test_reject_unusable_incumbents_and_inconsistent_bounds(tmp_path, monkeypatch, x, fun, bound, issue):
    fake_solver(monkeypatch, x, fun, bound=bound)
    out = check(tmp_path, fixture(tmp_path, 'milp'))
    assert out['status'] == 'FAIL' and out['comparison'] == 'UNAVAILABLE'
    assert out['issues'][0]['code'] == issue and 'optimum' not in out['metrics']
    json.dumps(out, allow_nan=False)


def test_feasibility_tolerance_cannot_close_an_exact_certificate(tmp_path, monkeypatch):
    fake_solver(monkeypatch, [2.5, 2.00000001], -11.50000002)
    out = check(tmp_path, fixture(tmp_path))
    assert out['details']['optimality'] == 'WITHIN_TOLERANCE_ONLY'
    assert out['comparison'] == 'UNAVAILABLE' and 'optimum' not in out['metrics']
    assert out['metrics']['lower_bound'] == '10.000000'


def test_integer_projection_rechecked_against_original_cost(tmp_path, monkeypatch):
    fake_solver(monkeypatch, [1.99999999, 2.5], -10.99999997)
    out = check(tmp_path, fixture(tmp_path, 'milp'))
    assert out['details']['candidate']['standard'] == '2'
    assert out['metrics']['candidate'] == '11.000000'


def test_missing_solver_is_actionable(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, 'scipy', None)
    with pytest.raises(ValueError, match='pip install'):
        check(tmp_path, fixture(tmp_path))


@pytest.mark.parametrize('update', [
    {'node_limit': 2}, {'node_limit': True}, {'time_limit': 0}, {'time_limit': 301},
    {'integer_variables': ['standard', 'standard']}, {'integer_variables': ['absent']},
])
def test_invalid_limits_and_integer_ids(tmp_path, update):
    spec = fixture(tmp_path)
    spec.update(update)
    with pytest.raises(ValueError):
        check(tmp_path, spec)


@scipy
@pytest.mark.parametrize('direction', ['min', 'max'])
def test_bounds_contain_small_enumerated_optimum(tmp_path, direction):
    spec = fixture(tmp_path)
    spec.update(integer_variables=['standard', 'premium'], direction=direction,
                objective={'standard': -2, 'premium': 3})
    spec['constraints'].append(dict(id='demand', coefficients={'standard': 1, 'premium': 1}, op='>=', rhs=3))
    possible = [-2 * x + 3 * y for x in range(6) for y in range(6)
                if 2 * x + y <= 7 and 3 <= x + y <= 4.5]
    truth = (min if direction == 'min' else max)(possible)
    out = check(tmp_path, spec)
    cert = out['details']['certificate']
    assert out['status'] == 'CHECKS_PASS' and float(out['metrics']['candidate']) == truth
    assert Fraction(cert['lower_bound']) <= truth <= Fraction(cert['upper_bound'])
    assert Fraction(cert['gap']) == Fraction(cert['upper_bound']) - Fraction(cert['lower_bound'])
