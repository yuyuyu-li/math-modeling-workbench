"""Exercise the tour workflow against independent permutation and segment checks."""
from fractions import Fraction
from itertools import permutations
import json
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'workbench'))
from solutions import check_solution
from tours import held_karp, improve, lower_bound, nearest

DOC = ROOT / 'skills/modeling-workbench/references/tour.md'
CONF = {'manuscript': {'authoritative_source': 'paper.md'}}


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding='utf-8')


def example(root):
    blocks = re.findall(r'```json\n(.*?)\n```', DOC.read_text(encoding='utf-8'), re.S)
    spec, costs, claims = map(json.loads, blocks)
    write(root/spec['costs'], costs)
    (root/'paper.md').write_text('练习\n最短距离为 13.0 km。', encoding='utf-8')
    spec.update(claims)
    return spec, costs


def run(root, spec):
    write(root/'spec.json', spec)
    return check_solution(root, 'spec.json', CONF)


def cost(d, path):
    return sum(d[path[i-1]][path[i]] for i in range(1, len(path)))


@pytest.mark.parametrize('symmetric', [True, False])
@pytest.mark.parametrize('n', range(3, 9))
def test_dp_and_bound_against_exhaustive_search(symmetric, n):
    rng = random.Random(n)
    for _ in range(4):
        d = [[rng.randrange(18) if i != j else 0 for j in range(n)] for i in range(n)]
        if symmetric:
            for i in range(n):
                for j in range(i):
                    d[i][j] = d[j][i]
        truth = min(cost(d, (0,)+p+(0,)) for p in permutations(range(1,n)))
        optimum, path = held_karp(d)
        assert sorted(path[:-1]) == list(range(n)) and path[0] == path[-1] == 0
        assert optimum == truth == cost(d, path)
        assert lower_bound(d)[0] <= truth
        initial = nearest(d)
        improved, _, reason = improve(d, initial)
        assert reason == 'NO_IMPROVING_REVERSAL'
        assert truth <= cost(d, improved) <= cost(d, initial)
        for i in range(1, n):
            for j in range(i+1, n):
                alternative = improved[:i] + improved[i:j+1][::-1] + improved[j+1:]
                assert cost(d, improved) <= cost(d, alternative)


def test_guide_and_candidate_are_distinct(tmp_path):
    spec, costs = example(tmp_path)
    out = run(tmp_path, spec)
    assert out['status'] == 'CHECKS_PASS' and out['paper']['checks'][0]['line'] == 2
    assert out['details']['candidate_source'] == 'SOLVER'
    assert out['metrics']['gain'] == '2.000000'
    spec['candidate'] = 'route.json'
    route = ['D','A','B','C','D']
    write(tmp_path/'route.json', route)
    out = run(tmp_path, spec)
    assert out['details']['candidate_route'] == route
    assert out['comparison'] == 'TIED' and out['metrics']['gap'] == '2.000000'
    assert out['details']['optimality'] == 'BETTER_POINT_FOUND'
    legs = out['details']['best_legs']
    assert sum(Fraction(leg['cost']) for leg in legs) == 13
    for leg in legs:
        assert Fraction(leg['cost']) == costs[leg['origin']][leg['destination']]
    (tmp_path/'paper.md').write_text('最短距离为 15.0 km。', encoding='utf-8')
    out = run(tmp_path, spec)
    assert out['status'] == 'FAIL' and out['summary'] is None
    assert out['issues'][0]['expected'] == '13.0 km'


@pytest.mark.parametrize('route,code', [
    (['D','A','B','C'], 'TOUR_ENDPOINTS'),
    (['A','B','C','D','A'], 'TOUR_ENDPOINTS'),
    (['D','A','X','C','D'], 'TOUR_COVERAGE'),
    (['D','A','A','C','D'], 'TOUR_COVERAGE'),
    (['D','A','B','D','C','D'], 'TOUR_COVERAGE'),
    ([], 'TOUR_COVERAGE')])
def test_invalid_route_retains_independent_solution(tmp_path, route, code):
    spec, _ = example(tmp_path)
    write(tmp_path/'route.json', route)
    out = run(tmp_path, dict(spec, candidate='route.json'))
    assert code in {i['code'] for i in out['issues']}
    assert out['status'] == 'FAIL' and out['comparison'] == 'UNAVAILABLE'
    assert 'candidate' not in out['metrics'] and 'gain' not in out['metrics']
    assert out['metrics']['optimum'] == '13.000000'


@pytest.mark.parametrize('wrong', [None, True, -1, 'NaN', {}, []])
def test_bad_cost(tmp_path, wrong):
    spec, costs = example(tmp_path)
    costs['A']['B'] = wrong
    write(tmp_path/spec['costs'], costs)
    with pytest.raises(ValueError):
        run(tmp_path, spec)


def test_matrix_structure(tmp_path):
    spec, costs = example(tmp_path)
    for changes in [dict(start='absent'), dict(capacity=10), dict(baseline='x')]:
        with pytest.raises(ValueError):
            run(tmp_path, dict(spec, **changes))
    costs['D']['D'] = 5
    write(tmp_path/spec['costs'], costs)
    with pytest.raises(ValueError):
        run(tmp_path, spec)
    del costs['D']['D']
    write(tmp_path/spec['costs'], costs)
    with pytest.raises(ValueError):
        run(tmp_path, spec)


def test_bound_match_and_unproven_rounded_equality(tmp_path):
    spec, _ = example(tmp_path)
    ids = [str(i) for i in range(16)]
    spec['start'] = '0'
    costs = {i:{j:int(i!=j) for j in ids} for i in ids}
    write(tmp_path/spec['costs'], costs)
    (tmp_path/'paper.md').write_text('最短距离为 16.0 km。', encoding='utf-8')
    out = run(tmp_path, spec)
    assert out['status'] == 'CHECKS_PASS' and out['details']['proof'] == 'BOUND_MATCH'
    # All cheapest incoming/outgoing edges stay within two disjoint groups.
    for i in ids:
        for j in ids:
            if (int(i)<8) != (int(j)<8):
                costs[i][j] = '1.000000001' if int(i)<8 else '1.000000002'
    write(tmp_path/spec['costs'], costs)
    out = run(tmp_path, spec)
    assert out['details']['proof'] == 'UNVERIFIED'
    assert out['details']['bound_method'] == 'IN_OUT_MINIMA'
    assert out['metrics']['lower_bound'] == out['metrics']['best']
    assert Fraction(out['details']['exact_metrics']['bound_width']) == Fraction(3, 10**9)
    assert 'optimum' not in out['metrics'] and 'gap' not in out['metrics']
    assert out['issues'][0]['code'] == 'METRIC_UNAVAILABLE'
    del spec['claims']
    out = run(tmp_path, spec)
    assert out['status'] == 'CHECKS_PASS' and '未证实' in out['summary']


@pytest.mark.parametrize('n', [15, 150, 151])
def test_size_limits(tmp_path, n):
    spec, _ = example(tmp_path)
    del spec['claims']
    ids = [str(i) for i in range(n)]
    spec['start'] = '0'
    costs = {i: {j: int(i != j) for j in ids} for i in ids}
    write(tmp_path/spec['costs'], costs)
    if n > 150:
        with pytest.raises(ValueError, match='150'):
            run(tmp_path, spec)
        return
    out = run(tmp_path, spec)
    assert out['details']['proof'] == ('HELD_KARP' if n == 15 else 'BOUND_MATCH')
    assert len(out['details']['best_legs']) == n
    assert out['details']['exact_metrics']['optimum'] == str(n)


def test_cli_nested_bilingual_readonly(tmp_path):
    shutil.copytree(ROOT/'workbench/profiles', tmp_path/'workbench/profiles')
    cmd = [sys.executable, '-X', 'utf8', str(ROOT/'workbench/manage.py'), '--workspace', str(tmp_path)]
    subprocess.run(cmd+['init','demo','--contest','practice','--year','2026'], check=True, cwd=tmp_path)
    project = tmp_path/'projects/demo'
    spec, _ = example(project)
    del spec['claims']
    path = 'workflow_control/tour.json'
    write(project/path, spec)
    def snapshot():
        return {p:p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    before = snapshot()
    for lang in ('zh','en'):
        proc = subprocess.run(cmd+['solution-check','demo','--contract',path,'--report-language',lang],
                              cwd=project/'inputs', capture_output=True, encoding='utf-8', check=True)
        out = json.loads(proc.stdout)
        assert out['details']['proof'] == 'HELD_KARP'
        assert out['metrics']['optimum'] == '13.000000'
        assert set(out['sha256']) == {path,spec['costs']}
        assert ('minimum' if lang=='en' else '最小') in out['summary']
    assert snapshot() == before
