"""CLI checks on a historical publication series and synthetic directed tours."""
from fractions import Fraction
from itertools import permutations
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

WB = Path(__file__).resolve().parents[1]


@pytest.fixture
def benchmark(tmp_path):
    shutil.copytree(WB / 'profiles', tmp_path / 'workbench/profiles')

    def command(*args, expected=0):
        result = subprocess.run(
            [sys.executable, '-X', 'utf8', str(WB / 'manage.py'), '--workspace', str(tmp_path), *args],
            cwd=tmp_path, capture_output=True, encoding='utf-8',
        )
        assert result.returncode == expected, result.stderr + result.stdout
        return json.loads(result.stdout)

    command('init', 'bench', '--contest', 'practice', '--year', '2027',
            '--working-language', 'zh', '--submission-language', 'en', '--mode', 'practice')
    project = tmp_path / 'projects/bench'
    shutil.copytree(WB / 'examples/benchmarks', project / 'inputs/benchmarks')

    def check(kind, expected=0):
        return command('solution-check', 'bench', '--contract', 'inputs/benchmarks/' + kind + '.json',
                       '--report-language', 'en', expected=expected)

    return project, check


def test_first_release_reversal_and_step_claims(benchmark):
    root, check = benchmark
    data = root / 'inputs/benchmarks'
    values = json.loads((data / 'bls.json').read_text())['values']
    out = check('forecast')
    d, m = out['details'], out['metrics']
    assert out['comparison'] == 'WORSE' and d['selected'] == 'trend'
    assert m['validation_last_gain'] == '2.554834' and m['mae_gain'] == '-8.725275'
    assert m['last_mae'] == '730.000000' and m['test_mae'] == '738.725275'
    # Refit via centered covariance on releases 1..14 only.
    mean = Fraction(sum(values[:14]), 14)
    centered = [t - Fraction(15, 2) for t in range(1, 15)]
    slope = sum(t * (y - mean) for t, y in zip(centered, values)) / sum(t*t for t in centered)
    for k, row in enumerate(d['test']['trend']['rows'], 1):
        truth = values[13 + k]
        pred = mean + slope * (14 + k - Fraction(15, 2))
        assert row['origin'] == 14 and row['target'] == 14 + k
        assert Fraction(row['prediction_fraction']) == pred
        assert row['absolute_error'] == m[f'test_ae_{k}'] == f'{float(abs(truth - pred)):.6f}'
        gain = abs(values[13] - truth) - abs(pred - truth)
        assert row['last_gain'] == m[f'last_gain_{k}'] == f'{float(gain):.6f}'

    config = json.loads((root / 'project.json').read_text(encoding='utf-8'))
    config['manuscript']['authoritative_source'] = 'paper/en/results.md'
    (root / 'project.json').write_text(json.dumps(config), encoding='utf-8')
    spec = json.loads((data / 'forecast.json').read_text())
    spec['claims'] = [dict(metric='last_gain_2', anchor='Lead two gain', places=3)]
    (data / 'forecast.json').write_text(json.dumps(spec), encoding='utf-8')
    (root / 'paper/en/results.md').write_text('Lead two gain -8.725 bp.', encoding='utf-8')
    assert check('forecast')['paper']['status'] == 'MATCHED'
    (root / 'paper/en/results.md').write_text('Lead two gain 8.725 bp.', encoding='utf-8')
    assert check('forecast', expected=1)['issues'][0]['code'] == 'PAPER_VALUE_OR_UNIT'


def test_holdout_perturbation_changes_only_errors_and_refit(benchmark):
    root, check = benchmark
    data = root / 'inputs/benchmarks'
    spec = json.loads((data / 'forecast.json').read_text())
    (data / 'forecast.json').write_text(json.dumps(dict(spec, season=3)), encoding='utf-8')
    before = check('forecast')
    series = json.loads((data / 'bls.json').read_text())
    series['values'][-3:] = [310, 320, 330]
    (data / 'bls.json').write_text(json.dumps(series), encoding='utf-8')
    after = check('forecast')
    a, b = before['details'], after['details']
    assert a['validation'] == b['validation'] and a['selected'] == b['selected']
    assert a['future'] != b['future']
    for name in a['test']:
        old = a['test'][name]['rows']
        new = b['test'][name]['rows']
        assert [r['prediction_fraction'] for r in old] == [r['prediction_fraction'] for r in new]
    for out in before, after:
        m = out['metrics']
        assert float(m['seasonal_gain']) == pytest.approx(
            sum(float(m[f'seasonal_gain_{i}']) for i in range(1, 4)) / 3, abs=1e-6)


def test_directed_route_and_dual_witness(benchmark):
    root, check = benchmark
    costs = json.loads((root / 'inputs/benchmarks/roads.json').read_text())
    out = check('tour')
    d, m = out['details'], out['details']['exact_metrics']

    def duration(path):
        return sum(costs[i][j] for i, j in zip(path, path[1:]))

    routes = [['H', *p, 'H'] for p in permutations(sorted(set(costs) - {'H'}))]
    assert len(routes) == 120
    best = min(routes, key=duration)
    assert d['best_route'] == best and duration(best) == 46 and duration(best[::-1]) == 89
    assert m['candidate'] == '93' and m['baseline'] == '71' and m['heuristic'] == '47'
    assert m['gap'] == '47' and m['gain'] == '-22' and out['comparison'] == 'WORSE'
    for label in ('candidate', 'baseline', 'best'):
        path = d[label + '_route']
        legs = d[label + '_legs']
        assert [(leg['origin'], leg['destination']) for leg in legs] == list(zip(path, path[1:]))
        assert sum(Fraction(leg['cost']) for leg in legs) == duration(path) == Fraction(m[label])
    cert = d['bound_certificate']
    assert d['bound_method'] == 'ROW_COLUMN_REDUCTION'
    assert sum(Fraction(v) for side in cert.values() for v in side.values()) == Fraction(m['lower_bound']) == 44
    for i, j in permutations(costs, 2):
        assert Fraction(cert['outgoing'][i]) + Fraction(cert['incoming'][j]) <= costs[i][j]


def test_bound_match_above_dp_limit(benchmark):
    root, check = benchmark
    folder = root / 'inputs/benchmarks'
    names = ['H'] + [str(i) for i in range(1, 16)]
    roads = {a: {b: 1 + i % 3 + j % 4 if i != j else 0 for j, b in enumerate(names)}
             for i, a in enumerate(names)}
    (folder / 'roads.json').write_text(json.dumps(roads), encoding='utf-8')
    (folder / 'candidate.json').write_text(json.dumps(names + ['H']), encoding='utf-8')
    d = check('tour')['details']
    assert d['proof'] == 'BOUND_MATCH'
    assert d['bound_method'] == 'ROW_COLUMN_REDUCTION'
    assert Fraction(d['exact_metrics']['optimum']) == sum(1 + i % 3 + i % 4 for i in range(16))
