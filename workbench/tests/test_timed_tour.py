"""Forward runs on fresh workspaces only. All costs and routes here are synthetic."""
from fractions import Fraction
from itertools import permutations
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import sys

import pytest

WB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WB))
import timed_tour as tour

SMALL = 'inputs/benchmarks/tour.json'
LARGE = 'inputs/timed-tour/tour.json'
TARGET = 'results/tour-v1.json'


@pytest.fixture
def project(tmp_path):
    shutil.copytree(WB / 'examples/benchmarks', tmp_path / 'inputs/benchmarks')
    return tmp_path


def test_real_cli_16_stops_resume_verify_and_register(tmp_path):
    base = tmp_path / '练习 独立目录'
    shutil.copytree(WB / 'profiles', base / 'workbench/profiles')

    def cli(*args, code=0):
        proc = subprocess.run([sys.executable, '-X', 'utf8', '-S', str(WB/'manage.py'),
                               '--workspace', str(base), *args], encoding='utf-8',
                              cwd=base, capture_output=True)
        assert proc.returncode == code, proc.stdout + proc.stderr
        return json.loads(proc.stderr if code else proc.stdout)

    cli('init', 'fleet', '--contest', 'practice', '--year', '2027', '--mode', 'practice')
    p = base / 'projects/fleet'
    shutil.copytree(WB / 'examples/timed-tour', p / 'inputs/timed-tour')
    old = cli('solution-check', 'fleet', '--contract', LARGE)
    assert old['details']['proof'] == 'UNVERIFIED'
    assert old['metrics']['best'] == '209.000000'
    cmd = ['tour-run', 'fleet', '--contract', LARGE]
    assert 'No tour checkpoint' in cli(*cmd, '--status', code=2)['error']
    assert not (p/TARGET).exists()
    first = cli(*cmd, '--nodes', '10')
    assert first['last_slice']['stop'] == 'NODE_LIMIT' and first['nodes_total'] == 10
    assert first['status'] == 'FEASIBLE' and first['proof'] == 'UNVERIFIED'
    assert first['metrics']['lower_bound'] == '156' and first['metrics']['best'] == '209'
    assert 'optimum' not in first['metrics']
    assert cli(*cmd, '--status') == first

    solved = cli(*cmd, '--seconds', '30')
    assert solved['last_slice']['expanded'] == 100 and solved['nodes_total'] == 110
    assert solved['status'] == 'OPTIMAL_IN_MODEL' and solved['proof'] == 'PREFIX_COVER'
    assert solved['blocks'] == 855 and solved['tours_covered'] == math.factorial(15)
    assert solved['metrics']['optimum'] == solved['metrics']['lower_bound'] == '164'
    assert solved['metrics']['savings_vs_baseline'] == '45'
    path = solved['best_route']
    roads = json.loads((p/'inputs/timed-tour/roads.json').read_bytes())
    assert path[0] == path[-1] == 'Hub' and sorted(path[:-1]) == sorted(roads)
    assert sum(roads[a][b] for a, b in zip(path, path[1:])) == 164
    state = p / TARGET
    stamp = state.stat().st_mtime_ns
    audit = cli(*cmd, '--verify')
    assert audit.pop('verification')['held_karp'] == 'OPTIMUM_MATCHED'
    assert audit == solved == cli(*cmd) and state.stat().st_mtime_ns == stamp
    record = cli('result-add', 'fleet', '--result-id', 'route_minutes', '--source', TARGET,
                 '--key', 'result', '--key', 'metrics', '--key', 'optimum',
                 '--scope', 'fixed directed costs', '--unit', 'min')
    assert record['value'] == '164' and record['verification'] == 'PROVIDED'


def test_timeout_and_repeated_slices_equal_one_shot(project, monkeypatch):
    with monkeypatch.context() as patch:
        clock = iter([0, 0.001])
        patch.setattr(tour, 'monotonic', lambda: next(clock))
        out = tour.run_tour(project, SMALL, seconds=0.0001)
    assert out['last_slice']['stop'] == 'TIME_LIMIT'
    assert out['metrics']['candidate'] == '93' and out['metrics']['baseline'] == '71'
    assert out['metrics']['lower_bound'] == '44' and out['metrics']['best'] == '47'
    check = tour.run_tour(project, SMALL, verify=True)
    assert check['verification']['held_karp'] == 'OPTIMUM_WITHIN_BOUNDS'
    assert check['status'] == 'FEASIBLE' and 'optimum' not in check['metrics']
    for i in range(4):
        nxt = tour.run_tour(project, SMALL, nodes=1)
        assert nxt['nodes_total'] == i+1
        assert int(out['metrics']['lower_bound']) <= int(nxt['metrics']['lower_bound']) <= 46
        assert 46 <= int(nxt['metrics']['best']) <= int(out['metrics']['best'])
        out = nxt
    assert out['status'] == 'OPTIMAL_IN_MODEL'
    original = (project/TARGET).read_bytes()
    whole = tour.run_tour(project, SMALL, run='v2')
    assert whole['metrics'] == out['metrics'] and whole['best_route'] == out['best_route']
    assert whole['blocks'] == 11 and whole['metrics']['optimum'] == '46'
    assert (project/TARGET).read_bytes() == original


def test_resume_last_complete_periodic_save_on_keyboard_interrupt(project, monkeypatch):
    original = tour.Model.bound

    def interrupt(self, path):
        if len(path) == 3:
            raise KeyboardInterrupt
        return original(self, path)

    with monkeypatch.context() as patch:
        clock = iter([0, 0, 2.1, 2.2, 2.3])
        patch.setattr(tour, 'monotonic', lambda: next(clock))
        patch.setattr(tour.Model, 'bound', interrupt)
        with pytest.raises(ValueError, match='Interrupted'):
            tour.run_tour(project, SMALL)
    state = tour.run_tour(project, SMALL, status=True)
    assert state['nodes_total'] == 1 and state['last_slice']['stop'] == 'IN_PROGRESS'
    assert tour.run_tour(project, SMALL)['last_slice']['expanded'] == 3


def test_failed_atomic_replace_retains_old_version(project, monkeypatch):
    out = tour.run_tour(project, SMALL, nodes=1)
    replace = tour.os.replace

    def fail_final_move(a, b):
        if Path(b) == project/TARGET:
            raise OSError('interrupted replace')
        replace(a, b)

    monkeypatch.setattr(tour.os, 'replace', fail_final_move)
    with pytest.raises(OSError, match='interrupted replace'):
        tour.run_tour(project, SMALL)
    assert tour.run_tour(project, SMALL, status=True) == out


@pytest.mark.parametrize('source', ['tour.json', 'candidate.json', 'roads.json'])
def test_stale_source_requires_separate_version(project, source):
    tour.run_tour(project, SMALL, nodes=1)
    checkpoint = (project/TARGET).read_bytes()
    path = project / 'inputs/benchmarks' / source
    data = json.loads(path.read_bytes())
    if source == 'tour.json':
        data['unit'] = 's'
    elif source == 'candidate.json':
        data.reverse()
    else:
        data['A']['B'] += 1
    path.write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(ValueError, match='STALE'):
        tour.run_tour(project, SMALL)
    assert (project/TARGET).read_bytes() == checkpoint
    assert tour.run_tour(project, SMALL, run='v2')['status'] == 'OPTIMAL_IN_MODEL'


@pytest.mark.parametrize('fault,pattern', [
    ('missing', 'Missing tour blocks'), ('overlap', 'Overlapping'), ('invalid', 'Invalid prefix'),
    ('bound', 'recomputation'), ('route', 'recomputation'), ('stop', 'stop reason'),
    ('solver', 'STALE'), ('proof', 'recomputation'), ('damaged', 'checksum'),
])
def test_even_rehashed_false_certificate_fails_closed(project, fault, pattern):
    tour.run_tour(project, SMALL, nodes=1)
    target = project / TARGET
    state = json.loads(target.read_bytes())
    if fault == 'missing':
        state['prefixes'].pop()
    elif fault == 'overlap':
        state['prefixes'][0] = state['prefixes'][1]
    elif fault == 'invalid':
        state['prefixes'][0] = '0000'
    elif fault == 'bound':
        state['result']['metrics']['lower_bound'] = '47'
    elif fault == 'route':
        state['result']['best_route'].pop()
    elif fault == 'stop':
        state['slice']['stop'] = 'BOUND_MATCH'
    elif fault == 'solver':
        state['identity']['solver']['tours.py'] = '0'*64
    else:
        state['result']['status'] = 'OPTIMAL_IN_MODEL'
    if fault != 'damaged':
        state.pop('sha256')
        state['sha256'] = tour._hash(state)
    raw = json.dumps(state).encode()
    target.write_bytes(raw)
    with pytest.raises(ValueError, match=pattern):
        tour.run_tour(project, SMALL)
    assert target.read_bytes() == raw


def test_resource_ceiling_is_not_a_proof(project, monkeypatch):
    monkeypatch.setattr(tour, 'MAX_BLOCKS', 5)
    out = tour.run_tour(project, SMALL)
    assert out['last_slice']['stop'] == 'PARTITION_LIMIT'
    assert out['status'] == 'FEASIBLE' and 'optimum' not in out['metrics']
    assert out == tour.run_tour(project, SMALL)


@pytest.mark.parametrize('kwargs', [
    dict(nodes=0), dict(nodes=True), dict(seconds=0), dict(seconds=float('nan')),
    dict(seconds=float('inf')), dict(run='../private'), dict(status=True, verify=True),
])
def test_invalid_budget_or_path_is_read_only(project, kwargs):
    with pytest.raises(ValueError):
        tour.run_tour(project, SMALL, **kwargs)
    assert not (project/TARGET).exists()


def test_contract_validation_and_pinned_costs(project):
    spec = json.loads((project/SMALL).read_bytes())
    costs = spec['costs']
    for ref in ('../roads.json', dict(path=costs, sha256='a'*64)):
        (project/SMALL).write_text(json.dumps(dict(spec, costs=ref)), encoding='utf-8')
        with pytest.raises(ValueError):
            tour.run_tour(project, SMALL)
    (project/SMALL).write_text(json.dumps(spec), encoding='utf-8')
    (project/spec['candidate']).write_bytes(b'["H","A"]')
    with pytest.raises(ValueError, match='Invalid candidate'):
        tour.run_tour(project, SMALL)
    (project/costs).write_bytes(b'{"H": {}, "H": {}}')
    with pytest.raises(ValueError, match='Duplicate JSON'):
        tour.run_tour(project, SMALL)
    assert not (project/TARGET).exists()


def test_refuse_unrelated_existing_file(project):
    target = project / TARGET
    target.parent.mkdir()
    target.write_bytes(b'{"keep":1}')
    with pytest.raises(ValueError):
        tour.run_tour(project, SMALL)
    assert target.read_bytes() == b'{"keep":1}'


@pytest.mark.parametrize('symmetric', [False, True])
def test_every_prefix_bound_against_exhaustive_completions(tmp_path, symmetric):
    rng = random.Random(82)
    for n in range(3, 8):
        names = ['起点'] + [f'站{i}' for i in range(1, n)]
        d = [[rng.randrange(40) if i != j else 0 for j in range(n)] for i in range(n)]
        if symmetric:
            d = [[d[min(i,j)][max(i,j)] for j in range(n)] for i in range(n)]
        roads = {a: {b: str(d[i][j]/8) for j, b in enumerate(names)} for i, a in enumerate(names)}
        (tmp_path/'roads.json').write_text(json.dumps(roads), encoding='utf-8')
        spec = dict(kind='tour', unit='min', start='起点', schema_version=1, costs='roads.json')
        (tmp_path/'spec.json').write_text(json.dumps(spec), encoding='utf-8')
        model = tour.Model(tmp_path, 'spec.json')
        optimum = {}
        for order in permutations(range(1, n)):
            route = (0,) + order + (0,)
            value = sum(d[a][b] for a, b in zip(route, route[1:]))
            for size in range(1, n):
                prefix = route[:size]
                optimum[prefix] = min(optimum.get(prefix, value), value)
        for path, value in optimum.items():
            lower = model.bound(path)
            assert tour._independent_bound(model, path) == lower
            assert Fraction(lower, model.scale) <= Fraction(value, 8)
        out = tour.run_tour(tmp_path, 'spec.json', run=f'v{n}')
        assert Fraction(out['metrics']['optimum']) == Fraction(optimum[(0,)], 8)


def test_exact_zero_and_verify_limit(tmp_path):
    names = [str(i) for i in range(17)]
    (tmp_path/'roads.json').write_text(json.dumps({a: dict.fromkeys(names, 0) for a in names}))
    spec = dict(kind='tour', unit='km', start='0', schema_version=1, costs='roads.json')
    (tmp_path/'spec.json').write_text(json.dumps(spec))
    out = tour.run_tour(tmp_path, 'spec.json')
    assert out['metrics']['optimum'] == '0' and out['nodes_total'] == 0
    assert tour.run_tour(tmp_path, 'spec.json', verify=True)['verification']['held_karp'] == 'SIZE_LIMIT'


def test_detect_input_change_during_search_without_publishing(project, monkeypatch):
    before = tour.run_tour(project, SMALL, nodes=1)
    original = tour.Model.bound

    def mutate(self, path):
        if len(path) == 3:
            (project/SMALL).write_bytes(b'{}')
        return original(self, path)

    monkeypatch.setattr(tour.Model, 'bound', mutate)
    with pytest.raises(ValueError, match='input changed'):
        tour.run_tour(project, SMALL)
    assert tour.digest(project/TARGET) == before['checkpoint_sha256']


def test_no_discount_from_decimal_rounding(project):
    data = project/'inputs/benchmarks/roads.json'
    costs = json.loads(data.read_bytes())
    costs['H']['B'] = '10.000000000000000000000000000001'
    data.write_text(json.dumps(costs), encoding='utf-8')
    out = tour.run_tour(project, SMALL)
    assert out['metrics']['optimum'] == '46.000000000000000000000000000001'
    assert tour.run_tour(project, SMALL, verify=True)['verification']['held_karp'] == 'OPTIMUM_MATCHED'


def test_mismatched_independent_checks_are_errors(project, monkeypatch):
    tour.run_tour(project, SMALL)
    with monkeypatch.context() as patch:
        patch.setattr(tour, '_independent_bound', lambda *_: 0)
        with pytest.raises(ValueError, match='Independent lower'):
            tour.run_tour(project, SMALL, verify=True)
    monkeypatch.setattr(tour.tours, 'held_karp', lambda _: (1, [0, 0]))
    with pytest.raises(ValueError, match='Held-Karp'):
        tour.run_tour(project, SMALL, verify=True)
