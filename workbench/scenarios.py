"""Single-period inventory decisions under a specified discrete demand law."""
from bisect import bisect_right
from decimal import Decimal
from fractions import Fraction
from itertools import accumulate
from math import lcm, log, sqrt
from random import Random


def _integer(x, field, lower=0, upper=1_000_000):
    if type(x) is not int or not lower <= x <= upper:
        raise ValueError(f'{field}: expected integer in [{lower}, {upper}]')
    return x


def _rate(x, field):
    if type(x) not in (int, float, Decimal):
        raise ValueError(f'{field}: expected a JSON number')
    value = Decimal(str(x))
    if (not value.is_finite() or not 0 <= value <= 1_000_000
            or value.as_tuple().exponent < -9):
        raise ValueError(f'{field}: use [0, 1000000] with at most 9 decimal places')
    if field.startswith('cost_weights'):
        if value > 1:
            raise ValueError(f'{field}: expected a weight in [0, 1]')
    elif value <= 0:
        raise ValueError(f'{field}: expected a positive value')
    return Fraction(value)


def _vector(spec, name, parse, minimum=2):
    raw = spec[name]
    if not isinstance(raw, list) or not minimum <= len(raw) <= 128:
        raise ValueError(f'{name}: expected an array of length {minimum}..128')
    values = [parse(value, f'{name}[{i}]') for i, value in enumerate(raw)]
    if name != 'probabilities' and values != sorted(set(values)):
        raise ValueError(f'{name}: values must be strictly increasing')
    return values


def _draw_counts(probabilities, seed, n):
    # Exact integer bins avoid rounding away a rare event at a CDF boundary.
    total = lcm(*(p.denominator for p in probabilities))
    edges = list(accumulate(int(p * total) for p in probabilities))
    rng = Random(seed)
    counts = [0] * len(edges)
    for _ in range(n):
        counts[bisect_right(edges, rng.randrange(total))] += 1
    return counts


def _losses(order, demand, holding, shortage):
    return [holding * max(order - d, 0) + shortage * max(d - order, 0) for d in demand]


def _simulation(losses, base, counts, n, m):
    # The histogram keeps all pairs together, including zero and negative gains.
    gains = [b - cost for b, cost in zip(base, losses)]
    mean = sum(c * g for c, g in zip(counts, gains)) / n
    sample_variance = sum(c * (g - mean) ** 2 for c, g in zip(counts, gains)) / (n - 1)
    radius = float(max(gains) - min(gains)) * sqrt(log(2 * m / 0.05) / (2 * n))
    return {
        'simulated_cost': float(sum(c * loss for c, loss in zip(counts, losses)) / n),
        'paired_savings': float(mean),
        'paired_se': sqrt(sample_variance / n),
        'paired_ci95': [float(mean) - radius, float(mean) + radius],
    }


def _decisions(costs, risks, weights):
    def dominates(a, b):
        return (costs[a] <= costs[b] and risks[a] <= risks[b]
                and (costs[a] < costs[b] or risks[a] < risks[b]))

    def normalize(values):
        lo, hi = min(values.values()), max(values.values())
        return {q: (x - lo) / (hi - lo) if hi > lo else 0 for q, x in values.items()}

    front = [q for q in costs if not any(dominates(a, q) for a in costs)]
    expense, risk = normalize(costs), normalize(risks)
    decisions = []
    for weight in weights:
        scores = {q: weight * expense[q] + (1 - weight) * risk[q] for q in front}
        best = min(scores.values())
        decisions.append({
            'cost_weight': float(weight),
            'best_orders': [q for q in front if scores[q] == best],
            'scores': [{'order': q, 'score': float(score)} for q, score in scores.items()],
        })
    return front, decisions


def run(spec: dict) -> dict:
    """Compare fixed orders using exact expectations and one paired simulation."""
    fields = {'demand', 'probabilities', 'orders', 'baseline', 'holding_cost',
              'shortage_cost', 'shortage_costs', 'cost_weights', 'seed', 'trials'}
    if not isinstance(spec, dict):
        raise ValueError('inventory: expected an object')
    if set(spec) != fields:
        raise ValueError(f'inventory: missing {sorted(fields - set(spec))}, '
                         f'unexpected {sorted(str(k) for k in set(spec) - fields)}')
    demand = _vector(spec, 'demand', _integer, 1)
    probs = _vector(spec, 'probabilities', _rate, 1)
    if len(probs) != len(demand) or sum(probs) != 1:
        raise ValueError('probabilities: match demand length and sum exactly to 1')
    orders = _vector(spec, 'orders', _integer)
    baseline = _integer(spec['baseline'], 'baseline')
    if baseline not in orders:
        raise ValueError('baseline: expected one of the orders')
    h = _rate(spec['holding_cost'], 'holding_cost')
    s = _rate(spec['shortage_cost'], 'shortage_cost')
    scenarios = _vector(spec, 'shortage_costs', _rate)
    weights = _vector(spec, 'cost_weights', _rate)
    if s not in scenarios:
        raise ValueError('shortage_costs: include the nominal shortage_cost')
    seed = _integer(spec['seed'], 'seed', 0, 2**32 - 1)
    n = _integer(spec['trials'], 'trials', 2)

    counts = _draw_counts(probs, seed, n)
    base = _losses(baseline, demand, h, s)
    expected_demand = sum(d * p for d, p in zip(demand, probs))
    rows, risks, warnings = [], {}, []
    costs = {price: {} for price in scenarios}
    for q in orders:
        # Analytic check via inventory balance and the truncated first moment.
        filled = sum(min(d, q) * p for d, p in zip(demand, probs))
        excess, unmet = q - filled, expected_demand - filled
        risks[q] = sum(p for d, p in zip(demand, probs) if d > q)
        for price in scenarios:
            costs[price][q] = h * excess + price * unmet
        losses = _losses(q, demand, h, s)
        if sum(p * loss for p, loss in zip(probs, losses)) != costs[s][q]:
            raise ValueError(f'order {q}: expected loss disagrees with inventory balance')
        rows.append({
            'order': q, 'expected_cost': float(costs[s][q]),
            'stockout_probability': float(risks[q]),
            'expected_excess': float(excess), 'expected_unmet': float(unmet),
            **_simulation(losses, base, counts, n, len(orders)),
        })

    nominal = costs[s]
    best_cost = min(nominal.values())
    best_orders = [q for q in orders if nominal[q] == best_cost]
    for row in rows:
        q = row['order']
        lo, hi = row['paired_ci95']
        if not lo <= float(nominal[baseline] - nominal[q]) <= hi:
            warnings.append(f'order {q}: exact savings outside simultaneous MC interval')
    if 0 in counts:
        warnings.append('some demand levels were not sampled')
    sensitivity = []
    for price, values in costs.items():
        minimum = min(values.values())
        sensitivity.append({
            'shortage_cost': float(price), 'best_cost': float(minimum),
            'best_orders': [q for q in orders if values[q] == minimum],
            'nominal_order_regret': float(values[best_orders[0]] - minimum),
        })
    front, rankings = _decisions(nominal, risks, weights)
    return {
        'status': 'CHECKS_PASS', 'seed': seed, 'trials': n,
        'sampling': 'iid_common_demand', 'interval': 'simultaneous_hoeffding_95',
        'demand_counts': [{'demand': d, 'count': c} for d, c in zip(demand, counts)],
        'baseline': baseline, 'baseline_cost': float(nominal[baseline]),
        'best_order': best_orders[0], 'best_orders': best_orders,
        'best_cost': float(best_cost), 'savings': float(nominal[baseline] - best_cost),
        'rows': rows, 'pareto_orders': front, 'rankings': rankings,
        'sensitivity': sensitivity, 'warnings': warnings,
    }


def check_scenario(base, relative):
    """Read once and bind the calculation to the exact input and engine."""
    from hashlib import sha256
    import json
    from pathlib import Path
    from experiments import inside, number, digest
    from solutions import unique_object

    path = inside(base, relative)
    raw = path.read_bytes()
    spec = json.loads(raw.decode('utf-8-sig'), parse_float=Decimal, parse_constant=number,
                      object_pairs_hook=unique_object)
    result = run(spec)
    result.update(input=relative, input_sha256=sha256(raw).hexdigest(),
                  engine_sha256=digest(Path(__file__)))
    return result
