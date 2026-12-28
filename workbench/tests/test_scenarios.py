"""Recompute synthetic one-period inventory examples independently."""
from decimal import Decimal
import json
import math
from pathlib import Path
import random
import statistics
import sys

import pytest

WB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WB))
import scenarios


@pytest.fixture
def spec():
    return json.loads((WB / 'examples/scenarios/inventory.json').read_text(encoding='utf-8'))


def test_inventory_expected_loss_and_decisions(spec):
    result = scenarios.run(spec)
    assert result['status'] == 'CHECKS_PASS' and not result['warnings']
    assert json.loads(json.dumps(result, allow_nan=False)) == result
    assert (result['baseline_cost'], result['best_cost'], result['savings']) == (41, 31, 10)
    assert result['best_order'] == 120 and result['pareto_orders'] == [120, 140]
    assert [r['best_orders'] for r in result['rankings']] == [[140], [140], [140], [120], [120]]
    assert [r['expected_cost'] for r in result['rows']] == [156, 86, 41, 31, 41]
    assert [r['stockout_probability'] for r in result['rows']] == [.9, .65, .3, .1, 0]
    assert [r['nominal_order_regret'] for r in result['sensitivity']] == [8, 2, 0, 0, 6]
    # Independent enumeration at each penalty, including the nominal one.
    for r in result['sensitivity']:
        def expected(q):
            return sum(max(q - d, r['shortage_cost'] * (d - q)) * p
                       for d, p in zip(spec['demand'], spec['probabilities']))
        assert r['best_cost'] == pytest.approx(min(map(expected, spec['orders'])))
        assert r['best_orders'] == [min(spec['orders'], key=expected)]


def test_common_draws_replayed_observation_by_observation(spec):
    state = random.getstate()
    result = scenarios.run(spec)
    assert random.getstate() == state
    assert result == scenarios.run(spec)
    # Each group of 20 equiprobable tickets realizes the specified demand PMF.
    tickets = [60] * 2 + [80] * 5 + [100] * 7 + [120] * 4 + [140] * 2
    rng = random.Random(spec['seed'])
    draws = [rng.choice(tickets) for _ in range(spec['trials'])]
    assert [r['count'] for r in result['demand_counts']] == [draws.count(d) for d in spec['demand']]
    for r in result['rows']:
        q = r['order']

        def gain(d):
            return max(100 - d, 4 * (d - 100)) - max(q - d, 4 * (d - q))

        samples = list(map(gain, draws))
        mean = statistics.mean(samples)
        span = max(map(gain, tickets)) - min(map(gain, tickets))
        half = span * math.sqrt(math.log(200) / (2 * len(draws)))
        assert r['paired_savings'] == pytest.approx(mean)
        assert r['simulated_cost'] == pytest.approx(result['rows'][2]['simulated_cost'] - mean)
        assert r['paired_se'] == pytest.approx(statistics.stdev(samples) / math.sqrt(len(draws)))
        assert r['paired_ci95'] == pytest.approx([mean - half, mean + half])
    other = scenarios.run(dict(spec, seed=911))
    assert other['demand_counts'] != result['demand_counts']
    for key in ('best_orders', 'best_cost', 'rankings', 'sensitivity'):
        assert other[key] == result[key]


def test_ties_constant_metrics_and_pareto_filter(spec):
    # Costs tie, but ordering 100 always covers demand. Keep both answers by cost.
    spec.update(demand=[0, 100], probabilities=[Decimal('0.5'), .5], orders=[0, 100],
                shortage_cost=1, trials=2)
    result = scenarios.run(spec)
    assert result['best_orders'] == [0, 100] and result['best_order'] == 0
    assert result['pareto_orders'] == [100]
    assert all(r['best_orders'] == [100] for r in result['rankings'])
    # Cost and stockout probability pull in opposite directions.
    result = scenarios.run(dict(spec, probabilities=[.75, .25]))
    assert result['rankings'][2]['best_orders'] == [0, 100]
    # Fixed demand, zero stockouts and deterministic paired differences.
    result = scenarios.run(dict(spec, demand=[0], probabilities=[1]))
    assert result['pareto_orders'] == [0]
    assert result['rows'][0]['paired_ci95'] == [100, 100]
    assert result['rows'][0]['paired_se'] == 0


def test_rare_demand_remains_in_error_bound_and_analytic_model(spec):
    result = scenarios.run(dict(spec, demand=[0, 140], probabilities=[.999999999, .000000001], trials=2))
    assert result['warnings'] and result['demand_counts'][1]['count'] == 0
    r = result['rows'][0]
    assert r['stockout_probability'] == 1e-9 and r['paired_se'] == 0
    assert r['paired_ci95'][0] < r['paired_savings'] < r['paired_ci95'][1]


def test_inventory_balance_detects_incorrect_cost_calculation(spec, monkeypatch):
    monkeypatch.setattr(scenarios, '_losses', lambda q, demand, h, s: [0] * len(demand))
    with pytest.raises(ValueError, match='inventory balance'):
        scenarios.run(spec)


@pytest.mark.parametrize('field, bad', [
    ('seed', True), ('trials', 1), ('trials', 1_000_001), ('demand', [1, 0]),
    ('orders', [0, 1, 1]), ('orders', [0, 100.0]), ('orders', [-1, 100]),
    ('baseline', 1), ('probabilities', [1]), ('probabilities', [.1] * 5),
    ('probabilities', [0, .25, .25, .25, .25]), ('shortage_costs', [1, 2]),
    ('shortage_cost', 0), ('holding_cost', '1'), ('holding_cost', float('nan')),
    ('holding_cost', float('inf')), ('holding_cost', 1e-10), ('holding_cost', -1),
    ('cost_weights', [0, 1.1]), ('cost_weights', [1]), ('unknown', 4),
])
def test_bad_inputs_identify_the_field(spec, field, bad):
    with pytest.raises(ValueError, match=field):
        scenarios.run(dict(spec, **{field: bad}))
