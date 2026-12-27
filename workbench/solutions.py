"""Read-only numerical checks and closed tour optimization on project artifacts."""
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from math import isqrt, prod
from pathlib import Path
import re

from experiments import digest, inside, number, text

MAX_POINTS = 50_000
MAX_TERMS = 2_000_000


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f'Duplicate JSON key: {key}')
        obj[key] = value
    return obj


def fields(obj, required, optional=()):
    if not isinstance(obj, dict):
        raise ValueError('Expected a JSON object')
    missing = set(required) - obj.keys()
    unknown = obj.keys() - set(required) - set(optional)
    if missing or unknown:
        raise ValueError(f'Missing fields {sorted(missing)}, unknown fields {sorted(unknown)}')


def scalar(value):
    d = number(value)
    if abs(d.as_tuple().exponent) > 100 or len(d.as_tuple().digits) > 100:
        raise ValueError('Numeric value exceeds supported precision or scale')
    return Fraction(d)


def vector(obj, label):
    if not isinstance(obj, dict) or not obj:
        raise ValueError(f'Expected a nonempty ID-to-number object for {label}')
    return {text(k, label): scalar(v) for k, v in obj.items()}


def integer(value, label):
    if type(value) is not int or abs(value) >= 10**100:
        raise ValueError(f'{label} requires a JSON integer of at most 100 digits')
    return value


def formatted(value, places, sqrt=False):
    """Round halves away from zero, including at exact square-root ties."""
    scale = 10 ** places
    magnitude = abs(value) * (scale ** 2 if sqrt else scale)
    if sqrt:
        floor = isqrt(magnitude.numerator // magnitude.denominator)
        rounded = floor + (4 * magnitude >= (2 * floor + 1) ** 2)
    else:
        rounded = (2 * magnitude.numerator + magnitude.denominator) // (2 * magnitude.denominator)
    sign = '-' if value < 0 and rounded else ''
    whole, tail = divmod(rounded, scale)
    return sign + str(whole) + (f'.{tail:0{places}d}' if places else '')


def dot(coefficients, point):
    return sum(weight * point[name] for name, weight in coefficients.items())


def optimization(spec, candidate, baseline, issues, metrics):
    direction = spec['direction']
    if direction not in ('min', 'max'):
        raise ValueError('direction must be min or max')
    sign = 1 if direction == 'min' else -1
    bounds = spec['bounds']
    if not isinstance(bounds, dict) or not bounds:
        raise ValueError('Expected nonempty variable bounds')
    for name, pair in bounds.items():
        text(name, 'variable')
        if not isinstance(pair, list) or len(pair) != 2 or integer(pair[0], name) > integer(pair[1], name):
            raise ValueError(f'Invalid bounds for {name}')
    objective = vector(spec['objective'], 'objective')
    fields(objective, bounds)
    constraints = {}
    if not isinstance(spec['constraints'], list):
        raise ValueError('Expected constraints array')
    for row in spec['constraints']:
        fields(row, ['id', 'coefficients', 'op', 'rhs'])
        key = text(row['id'], 'constraint ID')
        coefs = vector(row['coefficients'], key)
        fields(coefs, [], bounds)
        if key in constraints or row['op'] not in ('<=', '>=', '='):
            raise ValueError(f'Duplicate row or unsupported operator: {key}')
        constraints[key] = (coefs, row['op'], scalar(row['rhs']))

    def slack(point, row):
        coeffs, op, rhs = row
        diff = rhs - dot(coeffs, point)
        return diff if op == '<=' else -diff if op == '>=' else -abs(diff)

    plans = {}
    for label, point in [('candidate', candidate), ('baseline', baseline)]:
        fields(point, bounds)
        before = len(issues)
        for name, (lo, hi) in bounds.items():
            if point[name].denominator != 1 or not lo <= point[name] <= hi:
                issues.append(dict(code='VARIABLE_DOMAIN', plan=label, variable=name,
                                   actual=str(point[name]), bounds=[lo, hi]))
        margins = {k: slack(point, row) for k, row in constraints.items()}
        for key, margin in margins.items():
            if margin < 0:
                issues.append(dict(code='CONSTRAINT', plan=label, row=key, violation=str(-margin)))
        plans[label] = dict(feasible=len(issues) == before, slack={k: str(v) for k, v in margins.items()})
        if plans[label]['feasible']:
            metrics[label] = dot(objective, point)
    if not issues:
        metrics['gain'] = sign * (metrics['baseline'] - metrics['candidate'])

    points = prod(hi - lo + 1 for lo, hi in bounds.values())
    cost = len(bounds) + sum(len(row[0]) for row in constraints.values())
    result = dict(plans=plans, search_space=points if points.bit_length() <= 1024 else '>2^1024-1',
                  optimality='UNVERIFIED_LIMIT')
    if points > MAX_POINTS or points * cost > MAX_TERMS:
        return result
    best = None
    count = 0
    for values in product(*(range(lo, hi+1) for lo, hi in bounds.values())):
        point = dict(zip(bounds, values))
        if all(slack(point, row) >= 0 for row in constraints.values()):
            count += 1
            objective_value = dot(objective, point)
            if best is None or sign * objective_value < sign * best:
                best = objective_value
                result['optimal_point'] = point
    result.update(feasible_points=count, optimality='NO_FEASIBLE_POINT' if best is None else 'INVALID_CANDIDATE')
    if best is not None:
        metrics['optimum'] = best
        if 'candidate' in metrics:
            gap = sign * (metrics['candidate'] - best)
            metrics['gap'] = gap
            result['optimality'] = 'OPTIMAL_IN_MODEL' if gap == 0 else 'BETTER_POINT_FOUND'
    return result


def prediction(spec, candidate, baseline, load, issues, metrics):
    truth = vector(load(spec['truth']), 'truth')
    train = load(spec['train_ids'])
    if not isinstance(train, list) or not train or any(not isinstance(i, str) or not i.strip() for i in train):
        raise ValueError('Expected a nonempty training ID array of strings')
    if len(set(train)) != len(train):
        raise ValueError('Duplicate training ID')
    overlap = set(train).intersection(truth)
    if overlap:
        issues.append(dict(code='TRAIN_TEST_OVERLAP', ids=sorted(overlap)))
    for label, values in [('candidate', candidate), ('baseline', baseline)]:
        if truth.keys() != values.keys():
            issues.append(dict(code='SAMPLE_MISMATCH', plan=label, missing=sorted(truth.keys()-values.keys()),
                               extra=sorted(values.keys()-truth.keys())))
    result = dict(train_count=len(train), test_count=len(truth), time_check='NOT_REQUESTED')
    if 'time_index' in spec:
        times = vector(load(spec['time_index']), 'time_index')
        required = set(train).union(truth)
        if times.keys() != required:
            result['time_check'] = 'FAIL'
            issues.append(dict(code='TIME_ID_MISMATCH', missing=sorted(required-times.keys()),
                               extra=sorted(times.keys()-required)))
        else:
            last = max(times[i] for i in train)
            first = min(times[i] for i in truth)
            result['time_check'] = 'PASS' if last < first else 'FAIL'
            if last >= first:
                issues.append(dict(code='TIME_ORDER', last_train=str(last), first_test=str(first)))
    if issues:
        return result
    for label, values in [('candidate', candidate), ('baseline', baseline)]:
        errors = {i: abs(values[i] - y) for i, y in truth.items()}
        metrics[label + '_mae'] = sum(errors.values()) / len(truth)
        # Keep the exact mean square until the final decimal rendering.
        metrics[label + '_rmse'] = sum(e*e for e in errors.values()) / len(truth)
        result[label + '_worst_id'] = max(errors, key=errors.get)
    metrics['mae_gain'] = metrics['baseline_mae'] - metrics['candidate_mae']
    return result


def check_claims(claims, conf, read, render, metrics, unit, issues):
    if not isinstance(claims, list) or not claims:
        raise ValueError('claims must be a nonempty array when supplied')
    source = conf['manuscript']['authoritative_source']
    if not source or Path(source).suffix.lower() not in {'.md', '.txt', '.tex'}:
        raise ValueError('Select an authoritative UTF-8 Markdown, text or TeX source in project.json')
    manuscript = read(source).decode('utf-8-sig').replace('\r\n', '\n').replace('\r', '\n')
    checks = []
    seen = set()
    for claim in claims:
        fields(claim, ['metric', 'anchor', 'places'])
        name = text(claim['metric'], 'metric')
        anchor = text(claim['anchor'], 'anchor')
        places = integer(claim['places'], 'places')
        if not 0 <= places <= 12 or anchor in seen or '\n' in anchor or '\r' in anchor:
            raise ValueError('Use distinct single-line anchors and 0 to 12 decimal places')
        seen.add(anchor)
        if name not in metrics:
            issues.append(dict(code='METRIC_UNAVAILABLE', metric=name, anchor=anchor))
            continue
        pos = manuscript.find(anchor)
        if pos == -1 or manuscript.find(anchor, pos+1) != -1:
            issues.append(dict(code='ANCHOR_MISSING' if pos == -1 else 'ANCHOR_AMBIGUOUS', anchor=anchor))
            continue
        tail = manuscript[pos+len(anchor):]
        expected = render(name, places)
        pattern = (r'[ \t]*' + re.escape(expected) + r'[ \t]*' + re.escape(unit)
                   + r'(?=$|[\s,;:。；，、：！!?)）\]]|\.(?![0-9A-Za-z]))')
        match = bool(re.match(pattern, tail))
        check = dict(metric=name, anchor=anchor, line=manuscript.count('\n', 0, pos)+1,
                     expected=expected+' '+unit, matched=match)
        checks.append(check)
        if not match:
            issues.append(dict(code='PAPER_VALUE_OR_UNIT', **check))
    return checks


def summary(kind, details, values, unit, language):
    """Describe only checked evidence. Do not imply a rounded tie or a generalization result."""
    if kind in ('linear', 'min_cost_flow'):
        from operations import describe
        return describe(details, values, unit, language)
    if kind == 'tour':
        from tours import describe
        return describe(details, values, unit, language)
    if kind == 'forecast':
        from forecasting import describe
        return describe(details, values, unit, language)
    if kind == 'prediction':
        n = details['test_count']
        a, b = values['candidate_mae'], values['baseline_mae']
        r, s = values['candidate_rmse'], values['baseline_rmse']
        return (f'在给定的 {n} 个测试样本上，候选与基线的 MAE 分别为 {a} 和 {b} {unit}，'
                f'RMSE 分别为 {r} 和 {s} {unit}。' if language == 'zh' else
                f'On the {n} supplied test samples, the candidate and baseline had MAEs of {a} and {b} {unit} '
                f'and RMSEs of {r} and {s} {unit}, respectively.')
    a, b = values['candidate'], values['baseline']
    note = {
        'OPTIMAL_IN_MODEL': ('穷举证实候选达到该模型范围内的最优值。', 'Enumeration confirms optimality within this model.'),
        'BETTER_POINT_FOUND': ('穷举找到更优可行解。', 'Enumeration found a better feasible point.'),
        'UNVERIFIED_LIMIT': ('超出穷举预算，最优性未核验。', 'The search exceeded the enumeration budget. Optimality is unverified.')
    }[details['optimality']]
    return (f'在声明的约束下，候选与基线均可行，目标值分别为 {a} 和 {b} {unit}。' + note[0]
            if language == 'zh' else
            f'Both plans satisfy the stated constraints. Candidate and baseline objectives are {a} and {b} {unit}. ' + note[1])


def check_solution(root, relative, conf, language='zh'):
    root = Path(root).resolve()
    if language not in ('zh', 'en'):
        raise ValueError('Unsupported report language')
    versions = {}

    def read(ref):
        expected = None
        if isinstance(ref, dict):
            fields(ref, ['path', 'sha256'])
            expected = text(ref['sha256'], 'sha256').lower()
            ref = ref['path']
        path = inside(root, ref)
        if path in versions:
            raise ValueError('Expected distinct artifact paths: ' + ref)
        data = path.read_bytes()
        versions[path] = sha256(data).hexdigest()
        if expected is not None and versions[path] != expected:
            raise ValueError('STALE source: ' + ref)
        return data

    def load(ref):
        return json.loads(read(ref).decode('utf-8-sig'), parse_float=Decimal,
                          parse_constant=number, object_pairs_hook=unique_object)

    spec = load(relative)
    common = ['schema_version', 'kind', 'unit']
    if not isinstance(spec, dict) or integer(spec.get('schema_version'), 'schema_version') != 1:
        raise ValueError('Expected solution schema version 1')
    kind = spec.get('kind')
    if kind == 'integer_linear':
        fields(spec, common + ['candidate', 'baseline', 'bounds', 'objective', 'constraints', 'direction'], ['claims'])
    elif kind == 'linear':
        fields(spec, common + ['baseline', 'bounds', 'objective', 'constraints', 'direction', 'integer_variables'],
               ['claims', 'time_limit', 'node_limit'])
    elif kind == 'min_cost_flow':
        fields(spec, common + ['baseline', 'balances', 'arcs'], ['claims', 'time_limit'])
    elif kind == 'prediction':
        fields(spec, common + ['candidate', 'baseline', 'truth', 'train_ids'], ['time_index', 'claims'])
    elif kind == 'tour':
        fields(spec, common + ['start', 'costs'], ['candidate', 'claims'])
    elif kind == 'forecast':
        fields(spec, common + ['series', 'horizon', 'validation_blocks'], ['windows', 'season', 'claims'])
    else:
        raise ValueError('Expected integer_linear, prediction, forecast or tour (also supported: linear, min_cost_flow)')
    unit = text(spec['unit'], 'unit')
    if unit != unit.strip() or not unit.isprintable():
        raise ValueError('Use a printable unit without surrounding spaces')
    if kind in ('prediction', 'integer_linear'):
        candidate = vector(load(spec['candidate']), 'candidate')
        baseline = vector(load(spec['baseline']), 'baseline')
    issues = []
    metrics = {}
    if kind in ('linear', 'min_cost_flow'):
        from operations import solve
        details = solve(spec, load, issues, metrics)
        scope = ('有界线性模型。独立回代声明的条件，只有精确可行且证书闭合才确认最优。',
                 'Bounded linear model. Optimality requires exact feasibility and a matching verified bound.')
    elif kind == 'forecast':
        from forecasting import solve
        details = solve(spec, load, issues, metrics)
        scope = ('单条等间隔序列，假定各期数值当期可见。末段只检验一次。全量重拟合的未来值尚未验证。',
                 'One regular series with immediate observations. One terminal holdout. Future refit predictions are unverified.')
    elif kind == 'tour':
        from tours import solve
        details = solve(spec, load, issues, metrics)
        scope = ('仅适用于单条闭合路线、各点恰访一次、固定有向或对称成本。未建模容量或时间窗。',
                 'One closed tour with fixed directed or symmetric costs. No capacity or time-window constraints.')
    elif kind == 'integer_linear':
        details = optimization(spec, candidate, baseline, issues, metrics)
        scope = ('仅核对声明的整数模型和输入。最优性仅在完成穷举的模型范围内成立。',
                 'Checks the declared integer model only. Optimality requires completed enumeration within these bounds.')
    else:
        details = prediction(spec, candidate, baseline, load, issues, metrics)
        scope = ('仅按提供的划分和预测复算误差，未重训或排除特征泄漏。',
                 'Errors use the supplied split and predictions. No retraining or feature leakage audit was performed.')

    def render(key, places):
        return formatted(metrics[key], places, key.endswith('_rmse'))

    checks = []
    if 'claims' in spec:
        checks = check_claims(spec['claims'], conf, read, render, metrics, unit, issues)
    for path, version in versions.items():
        if digest(path) != version:
            raise ValueError('Source changed during check: ' + str(path.relative_to(root)))
    error_based = kind in ('prediction', 'forecast')
    gain = metrics.get('mae_gain' if error_based else 'gain')
    comparison = 'UNAVAILABLE'
    if gain is not None:
        comparison = 'BETTER' if gain > 0 else 'WORSE' if gain < 0 else 'TIED'
    values = {k: render(k, 6) for k in metrics}
    return {
        'status': 'FAIL' if issues else 'CHECKS_PASS', 'kind': kind, 'unit': unit,
        'scope': scope[language == 'en'], 'details': details,
        'comparison_metric': 'mae' if error_based else 'objective',
        'comparison': comparison, 'metrics': values,
        'summary': None if issues else summary(kind, details, values, unit, language),
        'paper': {'status': ('NOT_REQUESTED' if 'claims' not in spec else
                             'MATCHED' if len(checks) == len(spec['claims']) and all(c['matched'] for c in checks)
                             else 'FAIL'), 'checks': checks},
        'issues': issues, 'sha256': {p.relative_to(root).as_posix(): h for p, h in versions.items()}
    }
