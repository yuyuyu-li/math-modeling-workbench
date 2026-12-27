"""Expanding-origin forecasts, fixed validation blocks and a final untouched horizon."""
from decimal import Decimal, localcontext
from fractions import Fraction

from solutions import fields, formatted, integer, scalar


def decimal(x):
    return Decimal(x.numerator) / Decimal(x.denominator)


def line(xs, ys):
    """OLS intercept and slope, using exact input moments."""
    n = len(ys)
    sx, sy = sum(xs), sum(ys)
    denom = n * sum(x*x for x in xs) - sx*sx
    if not denom:
        raise ValueError('SINGULAR_DESIGN')
    slope = Fraction(n * sum(x*y for x, y in zip(xs, ys)) - sx*sy, denom)
    return (sy - slope*sx) / n, slope


def gm11(y, horizon):
    if min(y) <= 0:
        raise ValueError('NONPOSITIVE_GM_INPUT')
    total = y[0]
    background = []
    for v in y[1:]:
        background.append(total + v/2)
        total += v
    b, rate = line(background, y[1:])
    # Difference the cumulative response analytically to avoid subtracting large levels.
    with localcontext() as ctx:
        ctx.prec = 50
        r = decimal(rate)
        if abs(r)*(len(y)+horizon) > 400:
            raise ValueError('GM_EXPONENT_LIMIT')
        factor = (1 + r/2 + r*r/6) if abs(r) < Decimal('1e-15') else (r.exp()-1)/r
        initial = decimal(rate*y[0]+b) * factor
        predictions = [Fraction(initial*(r*(len(y)-1+j)).exp()) for j in range(horizon)]
        # Diagnostic only. No translation, truncation or automatic deletion of samples.
        low = (Decimal(-2)/(len(y)+1)).exp()
        high = (Decimal(2)/(len(y)+2)).exp()
        violations = sum(not low < decimal(a/bb) < high for a, bb in zip(y, y[1:]))
    return predictions, {'a': str(-rate), 'b': str(b), 'ratio_violations': violations}


def predict(name, y, h, season):
    if name == 'last':
        return [y[-1]]*h, {}
    if name == 'seasonal':
        return [y[-season + i % season] for i in range(h)], {'period': season}
    if name == 'trend':
        intercept, slope = line(range(len(y)), y)
        return [intercept + slope*(len(y)+i) for i in range(h)], {'slope': str(slope)}
    if name.startswith('mean_'):
        width = int(name.split('_')[1])
        return [sum(y[-width:])/width]*h, {'window': width}
    if name.startswith('ses_'):
        with localcontext() as ctx:
            ctx.prec = 50
            alpha = Decimal(name.split('_')[1])
            level = decimal(y[0])
            for v in y[1:]:
                level = alpha*decimal(v) + (1-alpha)*level
            return [Fraction(level)]*h, {'alpha': str(alpha)}
    if name == 'gm11':
        return gm11(y, h)
    raise ValueError('UNKNOWN_MODEL')


def errors(predicted, actual):
    residuals = [p-y for p, y in zip(predicted, actual)]
    n = len(residuals)
    return (sum(map(abs, residuals))/n, sum(e*e for e in residuals)/n, sum(residuals)/n)


def scores(predicted, actual):
    mae, mse, bias = errors(predicted, actual)
    return dict(mae=formatted(mae, 6), rmse=formatted(mse, 6, True), bias=formatted(bias, 6))


def rows(periods, origin, forecast, actual=None):
    return [dict(origin=periods[origin-1], target=periods[origin-1]+step, step=step,
                 predicted=formatted(p, 6), actual=formatted(actual[step-1], 6) if actual is not None else None,
                 prediction_fraction=str(p))
            for step, p in enumerate(forecast, 1)]


def setup(spec, data):
    fields(data, ['periods', 'values'])
    periods, values = data['periods'], data['values']
    if (not isinstance(periods, list) or not isinstance(values, list) or
            len(periods) != len(values) or not 1 <= len(values) <= 5000):
        raise ValueError('Expected equal arrays of 1 to 5000 periods and values')
    for i, t in enumerate(periods):
        integer(t, 'period')
        if i and t != periods[i-1]+1:
            raise ValueError('Periods must increase by one without gaps or duplicate IDs')
    h = integer(spec['horizon'], 'horizon')
    blocks = integer(spec['validation_blocks'], 'validation_blocks')
    if not 1 <= h <= 100 or not 2 <= blocks <= 30:
        raise ValueError('Expected horizon 1..100 and validation_blocks 2..30')
    initial = len(values) - (blocks+1)*h
    if initial < 4:
        raise ValueError('Need at least four initial training periods before validation and test')
    models = ['last']
    season = spec.get('season')
    if 'season' in spec:
        if not 2 <= integer(season, 'season') <= initial:
            raise ValueError('Season must be 2 or more and fit the first training block')
        models.append('seasonal')
    windows = spec.get('windows', [3])
    if not isinstance(windows, list) or not 1 <= len(windows) <= 10:
        raise ValueError('Expected one to ten moving-average windows')
    if any(not 2 <= integer(w, 'window') <= initial for w in windows) or len(set(windows)) != len(windows):
        raise ValueError('Use distinct windows from 2 through initial training length')
    models.extend(f'mean_{w}' for w in sorted(windows))
    models.extend(['ses_0.2', 'ses_0.5', 'ses_0.8', 'trend', 'gm11'])
    return periods, [scalar(v) for v in values], initial, h, season, models


def solve(spec, load, issues, metrics):
    periods, y, first, h, season, models = setup(spec, load(spec['series']))
    end = len(y)-h
    validation = {}
    losses = {}
    for name in models:
        predictions, folds = [], []
        for origin in range(first, end, h):
            try:
                p, fit = predict(name, y[:origin], h, season)
            except ValueError as exc:
                validation[name] = dict(status='EXCLUDED', reason=str(exc),
                                        failed_origin=periods[origin-1], folds=folds)
                break
            predictions.extend(p)
            folds.append(dict(fit=fit, rows=rows(periods, origin, p, y[origin:origin+h])))
        else:
            actual = y[first:end]
            losses[name] = errors(predictions, actual)[0]
            validation[name] = dict(status='SCORED', scores=scores(predictions, actual),
                                    by_step=[scores(predictions[j::h], actual[j::h]) for j in range(h)],
                                    folds=folds)
    # Model order breaks ties. Neither test errors nor refit diagnostics enter selection.
    selected = min(losses, key=losses.get)
    details = dict(selected=selected, comparison_baseline='last', initial_train=first, horizon=h, season=season,
                   validation=validation, validation_count=end-first, test_count=h,
                   test_start=periods[end], test={}, future=None)
    metrics['validation_mae'] = losses[selected]
    baselines = ['last'] + (['seasonal'] if season else [])
    absolute_errors = {}
    for name in dict.fromkeys(baselines + [selected]):
        try:
            p, fit = predict(name, y[:end], h, season)
        except ValueError as exc:
            issues.append(dict(code='TEST_FIT_FAILED', model=name, reason=str(exc)))
            return details
        actual = y[end:]
        mae, mse, bias = errors(p, actual)
        details['test'][name] = dict(fit=fit, rows=rows(periods, end, p, actual),
                                     scores=scores(p, actual))
        absolute_errors[name] = [abs(pred - truth) for pred, truth in zip(p, actual)]
        for row, error in zip(details['test'][name]['rows'], absolute_errors[name]):
            row['absolute_error'] = formatted(error, 6)
        if name == selected:
            metrics.update(test_mae=mae, test_rmse=mse, test_bias=bias)
        if name in ('last', 'seasonal'):
            metrics[name+'_mae'] = mae
            metrics[name+'_rmse'] = mse
    # Compare the same origin and target before rounding. Each test lead has
    # exactly one observation, unlike the validation scores pooled over folds.
    for name in baselines:
        metrics[f'validation_{name}_gain'] = losses[name] - losses[selected]
    for step, error in enumerate(absolute_errors[selected], 1):
        metrics[f'test_ae_{step}'] = error
        row = details['test'][selected]['rows'][step - 1]
        for name in baselines:
            gain = absolute_errors[name][step - 1] - error
            metrics[f'{name}_gain_{step}'] = gain
            row[f'{name}_gain'] = formatted(gain, 6)
    metrics['mae_gain'] = metrics['last_mae'] - metrics['test_mae']
    details['warnings'] = []
    if metrics['mae_gain'] < 0:
        details['warnings'].append('WORSE_THAN_LAST')
    if season:
        metrics['seasonal_gain'] = metrics['seasonal_mae'] - metrics['test_mae']
        if metrics['seasonal_gain'] < 0:
            details['warnings'].append('WORSE_THAN_SEASONAL')
    try:
        p, fit = predict(selected, y, h, season)
    except ValueError as exc:
        issues.append(dict(code='FUTURE_FIT_FAILED', model=selected, reason=str(exc)))
        return details
    details['future'] = dict(fit=fit, rows=rows(periods, len(y), p))
    if selected == 'gm11':
        fits = [fold['fit'] for fold in validation[selected]['folds']] + [details['test'][selected]['fit'], fit]
        if any(item['ratio_violations'] for item in fits):
            details['warnings'].append('GM_RATIO_VIOLATIONS')
    for step, value in enumerate(p, 1):
        metrics[f'forecast_{step}'] = value
    return details


def describe(details, values, unit, language):
    model, h = details['selected'], details['horizon']
    test, base = values['test_mae'], values['last_mae']
    warnings = {
        'WORSE_THAN_LAST': ('留出期误差高于末值基线。', ' Holdout MAE exceeded the last-value baseline.'),
        'WORSE_THAN_SEASONAL': ('留出期误差高于季节基线。', ' Holdout MAE exceeded the seasonal baseline.'),
        'GM_RATIO_VIOLATIONS': ('部分训练数据未通过级比诊断。', ' Some training data failed the level-ratio diagnostic.')
    }
    note = ''.join(warnings[code][language == 'en'] for code in details['warnings'])
    labels = {'trend': ('线性趋势回归', 'linear trend regression'),
              'last': ('末值法', 'the last-value baseline'),
              'seasonal': ('季节朴素法', 'the seasonal naive baseline'),
              'gm11': ('灰色模型 GM(1,1)', 'GM(1,1)')}
    if model.startswith('mean_'):
        n = model.split('_')[1]
        labels[model] = (f'{n} 期移动平均法', f'the {n}-period moving average')
    if model.startswith('ses_'):
        alpha = model.split('_')[1]
        labels[model] = (f'一次指数平滑法（α={alpha}）', f'simple exponential smoothing (α={alpha})')
    if language == 'zh':
        result = f'按滚动验证 MAE 选中{labels[model][0]}。最后 {h} 期的留出 MAE 为 {test} {unit}。'
        if model != 'last':
            result += f'末值法的 MAE 为 {base} {unit}。'
        if details['season'] and model != 'seasonal':
            result += f'季节朴素法的 MAE 为 {values["seasonal_mae"]} {unit}。'
        return result + note
    result = (f'Rolling validation selected {labels[model][1]} by MAE. '
              f'Its MAE over the final {h} held-out period{"s" if h > 1 else ""} was {test} {unit}.')
    if model != 'last':
        result += f' The last-value baseline had an MAE of {base} {unit}.'
    if details['season'] and model != 'seasonal':
        result += f' The seasonal naive MAE was {values["seasonal_mae"]} {unit}.'
    return result + note
