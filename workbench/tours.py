"""Single closed tour on a complete nonnegative cost matrix. No external solver."""
from collections import Counter
from fractions import Fraction
from math import lcm

from experiments import text
from solutions import fields, vector

EXACT_LIMIT = 15
SIZE_LIMIT = 150
MAX_MOVES = 60


def matrix(data, start):
    if not isinstance(data, dict) or not 3 <= len(data) <= SIZE_LIMIT:
        raise ValueError(f'Expected a complete matrix for 3 to {SIZE_LIMIT} stops')
    if text(start, 'start') not in data:
        raise ValueError('Unknown start stop')
    names = [start] + sorted(data.keys() - {start})
    costs = []
    scale = 1
    for i in names:
        row = vector(data[i], i)
        fields(row, names)
        if row[i] != 0 or min(row.values()) < 0:
            raise ValueError(f'Expected zero diagonal and nonnegative costs in row {i}')
        costs.append([row[j] for j in names])
        scale = lcm(scale, *(v.denominator for v in row.values()))
    # Exact integer arithmetic in the inner loops, even for decimal input.
    return names, [[int(v * scale) for v in row] for row in costs], scale


def route_cost(d, path):
    return sum(d[a][b] for a, b in zip(path, path[1:]))


def nearest(d):
    unused = set(range(1, len(d)))
    path = [0]
    while unused:
        stop = min(unused, key=lambda i: (d[path[-1]][i], i))
        path.append(stop)
        unused.remove(stop)
    return path + [0]


def improve(d, path):
    """Steepest segment reversal, accounting for every flipped internal arc."""
    n = len(d)
    for count in range(MAX_MOVES):
        prefix = [0]
        for a, b in zip(path, path[1:]):
            prefix.append(prefix[-1] + d[b][a] - d[a][b])
        best = 0
        for i in range(1, n - 1):
            a, b = path[i-1], path[i]
            for j in range(i+1, n):
                c, e = path[j], path[j+1]
                delta = d[a][c] + d[b][e] - d[a][b] - d[c][e] + prefix[j] - prefix[i]
                if delta < best:
                    best, left, right = delta, i, j
        if best == 0:
            return path, count, 'NO_IMPROVING_REVERSAL'
        path = path[:left] + path[left:right+1][::-1] + path[right+1:]
    return path, MAX_MOVES, 'MOVE_LIMIT'


def held_karp(d):
    """States map (visited non-depot bit mask, last stop) to (cost, predecessor)."""
    n = len(d)
    end = (1 << (n-1)) - 1
    dp = {}
    for mask in range(1, end+1):
        stops = [i for i in range(1, n) if mask & (1 << (i-1))]
        for last in stops:
            prev = mask ^ (1 << (last-1))
            dp[mask, last] = (min((dp[prev, k][0] + d[k][last], k) for k in stops if k != last)
                              if prev else (d[0][last], 0))
    cost, last = min((dp[end, i][0] + d[i][0], i) for i in range(1, n))
    path = [0]
    while last:
        path.append(last)
        parent = dp[end, last][1]
        end ^= 1 << (last-1)
        last = parent
    return cost, [0] + path[::-1]


def one_tree(d, root):
    """Deleting root from a tour leaves a spanning path and removes two incident edges."""
    remaining = [i for i in range(len(d)) if i != root]
    total = sum(sorted(d[root][i] for i in remaining)[:2])
    first = remaining.pop()
    cheapest = {i: d[first][i] for i in remaining}
    while cheapest:
        pivot = min(cheapest, key=cheapest.get)
        total += cheapest.pop(pivot)
        for i in cheapest:
            cheapest[i] = min(cheapest[i], d[pivot][i])
    return total


def reduced_costs(d):
    """Row potentials then residual column minima. Self-loops are forbidden."""
    vertices = range(len(d))
    row = [min(d[i][j] for j in vertices if i != j) for i in vertices]
    col = [min(d[i][j] - row[i] for i in vertices if i != j) for j in vertices]
    return row, col


def bound_witness(d):
    n = len(d)
    if all(d[i][j] == d[j][i] for i in range(n) for j in range(i)):
        return max(one_tree(d, i) for i in range(n)), 'ONE_TREE', None
    # Each cycle uses exactly one outgoing and one incoming arc per vertex.
    # Both reduction orders satisfy row[i] + col[j] <= d[i][j] for i != j.
    choices = [reduced_costs(d), reduced_costs(list(zip(*d)))[::-1]]
    row, col = max(choices, key=lambda pair: sum(pair[0]) + sum(pair[1]))
    bound = sum(row) + sum(col)
    minima = max(sum(choices[0][0]), sum(choices[1][1]))
    method = 'ROW_COLUMN_REDUCTION' if bound > minima else 'IN_OUT_MINIMA'
    return bound, method, (row, col)


def lower_bound(d):
    return bound_witness(d)[:2]


def parse_route(route, names, issues):
    if not isinstance(route, list) or not all(isinstance(x, str) and x.strip() for x in route):
        raise ValueError('Expected an array of stop IDs for the candidate')
    if not route or route[0] != names[0] or route[-1] != names[0]:
        issues.append(dict(code='TOUR_ENDPOINTS', required=names[0]))
    visits = Counter(route[:-1] if len(route) > 1 and route[0] == route[-1] else route)
    missing = sorted(set(names) - visits.keys())
    unknown = sorted(visits.keys() - set(names))
    repeated = sorted(i for i, count in visits.items() if count > 1)
    if missing or unknown or repeated or len(route) != len(names)+1:
        issues.append(dict(code='TOUR_COVERAGE', missing=missing, repeated=repeated, unknown=unknown))
    if not issues:
        return [names.index(i) for i in route]


def solve(spec, load, issues, metrics):
    names, d, scale = matrix(load(spec['costs']), spec['start'])
    supplied = 'candidate' in spec
    candidate = parse_route(load(spec['candidate']), names, issues) if supplied else None
    baseline = nearest(d)
    lower, method, potentials = bound_witness(d)
    certificate = None
    if potentials:
        certificate = {key: {name: str(Fraction(value, scale)) for name, value in zip(names, values)}
                       for key, values in zip(('outgoing', 'incoming'), potentials)}
    starts = [baseline]
    if candidate and candidate != baseline:
        starts.append(candidate)
    runs = [improve(d, path) for path in starts]
    heuristic = min((path for path, _, _ in runs), key=lambda path: route_cost(d, path))
    best = heuristic
    proof = 'UNVERIFIED'
    if len(d) <= EXACT_LIMIT:
        opt, best = held_karp(d)
        if opt != route_cost(d, best) or opt > route_cost(d, heuristic):
            raise ValueError('Inconsistent dynamic programming result')
        proof = 'HELD_KARP'
    upper = route_cost(d, best)
    if sorted(best[:-1]) != list(range(len(d))) or best[0] != 0 or best[-1] != 0 or lower > upper:
        raise ValueError('Inconsistent route or cost bounds')
    if lower == upper and proof == 'UNVERIFIED':
        proof = 'BOUND_MATCH'
    metrics.update(baseline=Fraction(route_cost(d, baseline), scale),
                   heuristic=Fraction(route_cost(d, heuristic), scale),
                   best=Fraction(upper, scale), lower_bound=Fraction(lower, scale),
                   bound_width=Fraction(upper-lower, scale))
    if proof != 'UNVERIFIED':
        metrics['optimum'] = metrics['best']
    if not supplied:
        candidate = best
    status = 'INVALID_CANDIDATE'
    if candidate:
        metrics['candidate'] = Fraction(route_cost(d, candidate), scale)
        metrics['gain'] = metrics['baseline'] - metrics['candidate']
        status = 'UNVERIFIED'
        if metrics['candidate'] > metrics['best']:
            status = 'BETTER_POINT_FOUND'
        elif 'optimum' in metrics:
            status = 'OPTIMAL_IN_MODEL'
        if 'optimum' in metrics:
            metrics['gap'] = metrics['candidate'] - metrics['optimum']

    def labels(path):
        return [names[i] for i in path] if path else None

    def legs(path):
        if not path:
            return None
        return [dict(origin=names[i], destination=names[j], cost=str(Fraction(d[i][j], scale)))
                for i, j in zip(path, path[1:])]

    return dict(stops=len(d), bound_method=method, proof=proof, optimality=status,
                bound_certificate=certificate,
                exact_metrics={name: str(value) for name, value in metrics.items()},
                candidate_source='FILE' if supplied else 'SOLVER',
                baseline_route=labels(baseline), candidate_route=labels(candidate),
                heuristic_route=labels(heuristic), best_route=labels(best),
                baseline_legs=legs(baseline), candidate_legs=legs(candidate), best_legs=legs(best),
                searches=[dict(start=labels(start), moves=moves, stop=reason,
                               cost=str(Fraction(route_cost(d, path), scale)))
                          for start, (path, moves, reason) in zip(starts, runs)])


def describe(details, values, unit, language):
    n = details['stops']
    cost = values['best']
    bound = values['lower_bound']
    proven = details['proof'] != 'UNVERIFIED'
    better = details['optimality'] == 'BETTER_POINT_FOUND'
    if language == 'zh':
        claim = (f'模型内最小总成本为 {cost} {unit}。' if proven else
                 f'已找到总成本为 {cost} {unit} 的可行路线，下界为 {bound} {unit}，最优性未证实。')
        return f'在给定的 {n} 点闭合巡回模型中，' + claim + ('该路线优于输入的候选路线。' if better else '')
    claim = (f'the minimum cost is {cost} {unit}.' if proven else
             f'a feasible route costs {cost} {unit} with a lower bound of {bound} {unit}. Optimality is unverified.')
    return f'For the supplied {n}-stop closed tour model, ' + claim + (' This improves on the input route.' if better else '')
