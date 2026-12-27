"""Bounded linear programs and single-commodity flow with independent rational checks."""
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite
from time import perf_counter

from experiments import text
from solutions import dot, fields, integer, scalar, vector

TOL = Fraction(1, 10**7)
STATUS = {0: 'SOLVER_OPTIMAL', 1: 'LIMIT', 2: 'INFEASIBLE', 3: 'UNBOUNDED', 4: 'SOLVER_ERROR'}


@dataclass
class Model:
    bounds: dict
    objective: dict
    rows: dict
    integers: set
    sign: int  # HiGHS minimizes the signed objective.


def linear(spec):
    if spec['direction'] not in ('min', 'max'):
        raise ValueError('direction must be min or max')
    objective = vector(spec['objective'], 'objective')
    fields(spec['bounds'], objective)
    bounds = {}
    for name, pair in spec['bounds'].items():
        if not isinstance(pair, list) or len(pair) != 2 or scalar(pair[0]) > scalar(pair[1]):
            raise ValueError(f'Invalid finite bounds for {name}')
        bounds[name] = tuple(map(scalar, pair))
    ids = spec['integer_variables']
    if (not isinstance(ids, list) or not all(isinstance(i, str) and i in bounds for i in ids)
            or len(ids) != len(set(ids))):
        raise ValueError('integer_variables must list distinct known variables')
    rows = {}
    if not isinstance(spec['constraints'], list):
        raise ValueError('Expected constraints array')
    for row in spec['constraints']:
        fields(row, ['id', 'coefficients', 'op', 'rhs'])
        key = text(row['id'], 'constraint ID')
        coefs = vector(row['coefficients'], key)
        fields(coefs, [], bounds)
        if key in rows or row['op'] not in ('<=', '>=', '='):
            raise ValueError(f'Duplicate row or unsupported operator: {key}')
        rows[key] = (coefs, row['op'], scalar(row['rhs']))
    return Model(bounds, objective, rows, set(ids), 1 if spec['direction'] == 'min' else -1)


def flow(spec):
    balances = vector(spec['balances'], 'balances')
    if sum(balances.values()) != 0:
        raise ValueError('Net supplies in balances must sum to zero')
    if not isinstance(spec['arcs'], list) or not spec['arcs']:
        raise ValueError('Expected a nonempty arcs array')
    rows = {node: ({}, '=', supply) for node, supply in balances.items()}
    bounds, costs = {}, {}
    for arc in spec['arcs']:
        fields(arc, ['id', 'from', 'to', 'capacity', 'cost'])
        key = text(arc['id'], 'arc ID')
        a, b = text(arc['from'], 'from'), text(arc['to'], 'to')
        capacity = scalar(arc['capacity'])
        if key in bounds or a == b or a not in rows or b not in rows or capacity < 0:
            raise ValueError(f'Invalid arc ID, endpoint or capacity: {key}')
        bounds[key] = (0, capacity)
        costs[key] = scalar(arc['cost'])
        rows[a][0][key], rows[b][0][key] = 1, -1
    return Model(bounds, costs, rows, set(), 1)


def inspect_plan(spec, model, point, label, issues):
    """Re-evaluate the delivered point, without solver slack, matrix or rounding of inputs."""
    fields(point, model.bounds)
    start = len(issues)
    errors = {}
    for key, (lo, hi) in model.bounds.items():
        x = point[key]
        error = max(lo - x, x - hi, 0)
        if error:
            errors[key] = str(error)
        if error > TOL or (key in model.integers and x.denominator != 1):
            issues.append(dict(code='VARIABLE_DOMAIN', plan=label, variable=key, actual=str(x),
                               bounds=[str(lo), str(hi)], integer=key in model.integers))
    if spec['kind'] == 'min_cost_flow':
        # Walk original directed arcs (out minus in), independently of the LP incidence matrix.
        residuals = {node: -scalar(value) for node, value in spec['balances'].items()}
        value = 0
        for arc in spec['arcs']:
            x = point[arc['id']]
            residuals[arc['from']] += x
            residuals[arc['to']] -= x
            value += scalar(arc['cost']) * x
        violations = {key: abs(x) for key, x in residuals.items()}
        code = 'FLOW_BALANCE'
    else:
        value = dot(model.objective, point)
        violations = {}
        for key, (coefs, op, rhs) in model.rows.items():
            diff = dot(coefs, point) - rhs
            violations[key] = abs(diff) if op == '=' else max(0, diff if op == '<=' else -diff)
        code = 'CONSTRAINT'
    for key, amount in violations.items():
        if amount > TOL:
            issues.append(dict(code=code, plan=label, row=key, violation=str(amount)))
    valid = len(issues) == start
    return value, dict(feasible=valid, exact_feasible=valid and not errors and not any(violations.values()),
                       bound_violations=errors, violations={k: str(v) for k, v in violations.items()},
                       objective=str(value))


def run_highs(model, limit, nodes):
    try:
        import scipy
        from scipy.optimize import Bounds, LinearConstraint, linprog, milp
    except (ImportError, OSError) as exc:
        raise ValueError('linear/min_cost_flow needs SciPy >= 1.9. Run python -m pip install "scipy>=1.9"') from exc

    c = [float(model.sign * model.objective[k]) for k in model.bounds]
    box = [(float(lo), float(hi)) for lo, hi in model.bounds.values()]
    matrix = {'=': [], '<=': []}
    rhs = {'=': [], '<=': []}
    for coefs, op, b in model.rows.values():
        sign = -1 if op == '>=' else 1
        group = '=' if op == '=' else '<='
        matrix[group].append([float(sign * coefs.get(k, 0)) for k in model.bounds])
        rhs[group].append(float(sign * b))
    start = perf_counter()
    lp = linprog(c, A_ub=matrix['<='] or None, b_ub=rhs['<='] or None,
                 A_eq=matrix['='] or None, b_eq=rhs['='] or None, bounds=box,
                 method='highs', options={'time_limit': limit})
    result = lp
    info = dict(scipy=scipy.__version__, method='HiGHS LP', seconds_per_solve=limit)
    if model.integers:
        constraints = [LinearConstraint(matrix[op], rhs[op] if op == '=' else -float('inf'), rhs[op])
                       for op in matrix if matrix[op]]
        info.update(method='HiGHS MILP', relaxation_status=int(lp.status), mip_rel_gap=0)
        options = {'time_limit': limit, 'mip_rel_gap': 0.0}
        if nodes is not None:
            options['node_limit'] = info['node_limit'] = nodes
        result = milp(c, integrality=[int(k in model.integers) for k in model.bounds],
                      bounds=Bounds(*zip(*box)), constraints=constraints or None,
                      options=options)
    info['elapsed_seconds'] = perf_counter() - start
    return result, lp, info


def certified_bound(model, lp):
    """Minimize a Lagrangian over the box exactly. Even inexact multipliers give valid bounds."""
    reduced = {k: model.sign * v for k, v in model.objective.items()}
    bound = 0
    multipliers = {}
    if lp.status == 0:
        duals = {'=': iter(lp.eqlin.marginals), '<=': iter(lp.ineqlin.marginals)}
        for key, (coefs, op, rhs) in model.rows.items():
            # linprog uses <= rows, including negated >= rows. Clamp to the correct sign.
            price = next(duals['=' if op == '=' else '<='])
            weight = -Fraction(str(float(price))) if isfinite(price) else 0
            if op != '=':
                weight = max(0, weight) * (-1 if op == '>=' else 1)
            multipliers[key] = str(weight)
            bound -= weight * rhs
            for k, coef in coefs.items():
                reduced[k] += weight * coef
    for k, (lo, hi) in model.bounds.items():
        bound += min(lo * reduced[k], hi * reduced[k])
    return model.sign * bound, multipliers


def finite(value):
    return value is not None and isfinite(value)


def solve(spec, load, issues, metrics):
    model = flow(spec) if spec['kind'] == 'min_cost_flow' else linear(spec)
    if len(model.bounds) * max(1, len(model.rows)) > 1_000_000:
        raise ValueError('Small models only: variables × rows must be at most 1,000,000')
    limit = scalar(spec.get('time_limit', 10))
    if not Fraction(1, 1000) <= limit <= 300:
        raise ValueError('time_limit must be in [0.001, 300] seconds per solve')
    nodes = None
    if 'node_limit' in spec:
        nodes = integer(spec['node_limit'], 'node_limit')
        if not model.integers or not 0 <= nodes <= 2**31 - 1:
            raise ValueError('node_limit requires an integer model and a nonnegative 32-bit count')
    baseline = vector(load(spec['baseline']), 'baseline')
    base, base_check = inspect_plan(spec, model, baseline, 'baseline', issues)
    if base_check['feasible']:
        metrics['baseline'] = base
    result, lp, info = run_highs(model, float(limit), nodes)
    sign = model.sign
    status = int(result.status)
    info.update(code=status, status=STATUS.get(status, 'UNKNOWN'), message=str(result.message))
    plans = {'baseline': base_check}
    details = dict(solver=info, plans=plans, direction='min' if sign == 1 else 'max',
                   absolute_tolerance=float(TOL), optimality='UNVERIFIED')
    dual, multipliers = certified_bound(model, lp)
    dual_name, primal_name = ('lower_bound', 'upper_bound') if sign == 1 else ('upper_bound', 'lower_bound')
    metrics[dual_name] = dual
    certificate = {dual_name: str(dual), 'multipliers': multipliers}
    details['certificate'] = certificate
    if base_check['exact_feasible']:
        metrics[primal_name] = base
        certificate[primal_name] = str(base)
    # Some linprog releases also populate MIP-only fields with placeholder zeros for LPs.
    reported = getattr(result, 'mip_dual_bound', None) if model.integers else None
    if model.integers and finite(getattr(result, 'mip_gap', None)):
        info['reported_relative_gap'] = float(result.mip_gap)
    if model.integers and finite(getattr(result, 'mip_node_count', None)):
        info['nodes'] = int(result.mip_node_count)
    if finite(reported):
        info['reported_bound'] = sign * float(reported)
    if status not in (0, 1):
        issues.append(dict(code='SOLVER_FAILURE', status=info['status']))
        return details
    if result.x is None or not all(map(finite, result.x)) or not finite(result.fun):
        issues.append(dict(code='NO_INCUMBENT', status=info['status']))
        return details
    raw = {k: str(float(x)) for k, x in zip(model.bounds, result.x)}
    point = vector(raw, 'candidate')
    # Project only near-integer solver coordinates. Recheck every row and the cost afterwards.
    delivered = raw.copy()
    for k in model.integers:
        if abs(point[k] - round(point[k])) <= TOL:
            point[k] = Fraction(round(point[k]))
            delivered[k] = str(point[k])
    info.update(raw_point=raw, reported_objective=sign * float(result.fun))
    details['candidate'] = delivered
    value, check = inspect_plan(spec, model, point, 'candidate', issues)
    plans['candidate'] = check
    if not check['feasible']:
        return details
    if abs(value - Fraction(str(info['reported_objective']))) > TOL:
        issues.append(dict(code='OBJECTIVE_MISMATCH', recomputed=str(value)))
        return details
    metrics['candidate'] = value
    if check['exact_feasible'] and (primal_name not in metrics or sign * (value - base) < 0):
        metrics[primal_name] = value
        certificate[primal_name] = str(value)
    if primal_name in metrics:
        best = metrics[primal_name]
        gap = sign * (best - dual)
        if gap < 0 or (finite(reported) and Fraction(str(float(reported))) > sign * best + TOL):
            issues.append(dict(code='BOUND_CONFLICT', best=str(best)))
            return details
        metrics['gap'] = gap
        certificate['gap'] = str(gap)
    if status == 0 and base_check['exact_feasible'] and sign * (value - base) > TOL:
        issues.append(dict(code='WORSE_THAN_FEASIBLE_BASELINE'))
        return details
    details['optimality'] = 'FEASIBLE_ONLY' if check['exact_feasible'] else 'WITHIN_TOLERANCE_ONLY'
    if check['exact_feasible'] and value == dual:
        details['optimality'] = 'OPTIMAL_IN_MODEL'
        metrics['optimum'] = value
    if not issues and base_check['exact_feasible'] and check['exact_feasible']:
        metrics['gain'] = sign * (base - value)
    return details


def describe(details, values, unit, language):
    a, b = values['candidate'], values['baseline']
    proven = details['optimality'] == 'OPTIMAL_IN_MODEL'
    status = details['solver']['status']
    if language == 'zh':
        return (f'求解器状态 {status}。候选与基线通过容差检查，目标值分别为 {a} 和 {b} {unit}。'
                + ('精确回代和界证实候选在声明模型内最优。' if proven else '候选最优性未独立证实。'))
    return (f'Solver status {status}. Candidate and baseline meet the stated tolerances at {a} and {b} {unit}. '
            + ('The exact point attains the verified bound.' if proven else 'Candidate optimality is unverified.'))
