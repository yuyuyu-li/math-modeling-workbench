"""End-to-end and independent numerical checks on synthetic time series."""
from fractions import Fraction
from hashlib import sha256
from itertools import accumulate
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'workbench'))
from forecasting import gm11, predict
from solutions import check_solution

GUIDE = ROOT/'skills/modeling-workbench/references/forecast.md'
CONF = {'manuscript': {'authoritative_source': 'draft.md'}}


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding='utf-8')


def example():
    return [json.loads(block) for block in re.findall(r'```json\n(.*?)\n```', GUIDE.read_text(encoding='utf-8'), re.S)]


def run(root, series, spec, lang='zh'):
    write(root/'spec.json', spec)
    write(root/'inputs/demand.json', series)
    return check_solution(root, 'spec.json', CONF, lang)


def test_guide_and_holdout_regression(tmp_path):
    series, spec, claims = example()
    (tmp_path/'draft.md').write_text('合成练习\n留出期 MAE 为 4.0 箱。', encoding='utf-8')
    out = run(tmp_path, series, dict(spec, **claims))
    d, m = out['details'], out['metrics']
    assert out['paper']['status'] == 'MATCHED' and out['comparison'] == 'WORSE'
    assert out['status'] == 'CHECKS_PASS' and d['warnings'] == ['WORSE_THAN_LAST']
    assert d['selected'] == 'trend' and d['validation_count'] == 4
    assert m['validation_mae'] == '0.000000' and m['test_mae'] == '4.000000'
    assert m['test_rmse'] == '4.123106' and m['test_bias'] == '4.000000'
    assert m['last_mae'] == '1.000000' and m['mae_gain'] == '-3.000000'
    assert m['forecast_1'] == '27.000000' and m['forecast_2'] == '28.600000'
    assert all(r['actual'] is None for r in d['future']['rows'])
    assert [r['target'] for r in d['future']['rows']] == [11,12]
    for model in d['validation'].values():
        assert [(r['origin'],r['target']) for f in model['folds'] for r in f['rows']] == [(4,5),(4,6),(6,7),(6,8)]
        assert len(model['by_step']) == 2
    assert d['validation']['last']['by_step'][1]['mae'] == '4.000000'
    (tmp_path/'draft.md').write_text('留出期 MAE 为 0.0 箱。', encoding='utf-8')
    out = run(tmp_path, series, dict(spec, **claims))
    assert out['status'] == 'FAIL' and out['summary'] is None
    assert out['issues'][0]['code'] == 'PAPER_VALUE_OR_UNIT'


def test_holdout_changes_cannot_reselect_or_change_test_forecasts(tmp_path):
    data, spec, _ = example()
    a = run(tmp_path, data, spec)['details']
    data['values'][-2:] = [-500, 10000]
    b = run(tmp_path, data, spec)['details']
    assert a['validation'] == b['validation'] and a['selected'] == b['selected']
    for name in a['test']:
        assert [r['predicted'] for r in a['test'][name]['rows']] == [r['predicted'] for r in b['test'][name]['rows']]
    assert a['future'] != b['future']


def test_fold_retrained_only_after_block(tmp_path):
    data, spec, _ = example()
    old = run(tmp_path, data, spec)['details']['validation']
    data['values'][4] = 110
    new = run(tmp_path, data, spec)['details']['validation']
    for name in old:
        a, b = old[name]['folds'][0], new[name]['folds'][0]
        assert a['fit'] == b['fit']
        assert [r['predicted'] for r in a['rows']] == [r['predicted'] for r in b['rows']]
    assert old['trend']['folds'][1]['fit'] != new['trend']['folds'][1]['fit']


def test_seasonal_repeats_no_observed_values_within_block(tmp_path):
    data, spec, _ = example()
    data.update(periods=list(range(20)), values=[2,8,4]*6+[2,8])
    out = run(tmp_path, data, dict(spec, horizon=5, season=3))
    assert out['details']['selected'] == 'seasonal' and out['comparison'] == 'BETTER'
    assert out['metrics']['seasonal_gain'] == '0.000000'
    assert out['summary'].count('季节朴素法') == 1
    en = run(tmp_path, data, dict(spec, horizon=5, season=3), 'en')
    assert en['summary'].lower().count('seasonal') == 1
    assert [Fraction(r['prediction_fraction']) for r in out['details']['future']['rows']] == [4,2,8,4,2]


def test_constant_and_nonpositive(tmp_path):
    data, spec, _ = example()
    for val in (0,-7,9):
        data['values'] = [val]*10
        out = run(tmp_path, data, spec)
        assert out['details']['selected'] == 'last' and out['comparison'] == 'TIED'
        assert out['summary'].count('末值') == 1
        gm = out['details']['validation']['gm11']
        if val <= 0:
            assert gm['status'] == 'EXCLUDED' and gm['failed_origin'] == 4
        else:
            assert gm['scores']['mae'] == '0.000000'


def test_smoothers_and_trend_hand_calculation():
    y = list(map(Fraction, [2,4,6,8]))
    for model, expected in [('last',8), ('mean_3',6), ('ses_0.5',Fraction(25,4))]:
        assert predict(model,y,3,None)[0] == [expected]*3
    assert predict('trend',y,3,None)[0] == [10,12,14]


def test_gm_against_normal_equations_and_cumulative_response():
    y = [31,34,36,40,42,46]
    totals = list(accumulate(y))
    x = [-(u+v)/2 for u,v in zip(totals,totals[1:])]
    z = y[1:]
    n = len(z)
    a = (n*sum(i*j for i,j in zip(x,z))-sum(x)*sum(z))/(n*sum(i*i for i in x)-sum(x)**2)
    b = (sum(z)-a*sum(x))/n
    levels = [(y[0]-b/a)*math.exp(-a*k)+b/a for k in range(len(y)-1,len(y)+3)]
    p, fit = gm11(list(map(Fraction, y)),3)
    assert float(Fraction(fit['a'])) == pytest.approx(a)
    assert [float(v) for v in p] == pytest.approx([v-u for u,v in zip(levels,levels[1:])],rel=1e-11)


def test_gm_diagnostic_and_failed_future_keeps_test(tmp_path):
    data, spec, _ = example()
    data['values'] = [10,15,22,33,49,74,111,167,250,375]
    out = run(tmp_path, data, spec)
    assert out['details']['selected'] == 'gm11'
    assert 'GM_RATIO_VIOLATIONS' in out['details']['warnings']
    data['values'][-1] = 0
    out = run(tmp_path, data, spec)
    assert out['status'] == 'FAIL' and out['issues'][0]['code'] == 'FUTURE_FIT_FAILED'
    assert out['details']['selected'] == 'gm11' and 'test_mae' in out['metrics']
    assert out['details']['future'] is None and 'forecast_1' not in out['metrics']


@pytest.mark.parametrize('change', [
    {'horizon':0}, {'horizon':True}, {'horizon':3}, {'validation_blocks':1},
    {'season':0}, {'season':5}, {'season':None}, {'windows':[2,2]},
    {'windows':[5]}, {'windows':[]}, {'test_selector':'mae'}, {'windows':[False]}])
def test_bad_contract(tmp_path, change):
    data, spec, _ = example()
    with pytest.raises(ValueError):
        run(tmp_path, data, dict(spec, **change))


@pytest.mark.parametrize('key,bad', [('periods', 4), ('periods', 2), ('periods', 21),
                                     ('periods',3.5), ('values',None), ('values',False), ('values','Inf')])
def test_bad_series(tmp_path, key, bad):
    data, spec, _ = example()
    data[key][2] = bad
    with pytest.raises(ValueError):
        run(tmp_path, data, spec)


def test_nested_readonly_cli_both_languages_and_pin(tmp_path):
    shutil.copytree(ROOT/'workbench/profiles', tmp_path/'workbench/profiles')
    cmd = [sys.executable, '-X', 'utf8', str(ROOT/'workbench/manage.py'), '--workspace', str(tmp_path)]
    subprocess.run(cmd+['init','demo','--contest','practice','--year','2026'], check=True, cwd=tmp_path)
    project = tmp_path/'projects/demo'
    data, spec, _ = example()
    path = 'workflow_control/forecast.json'
    source = project/spec['series']
    write(source, data)
    spec['series'] = dict(path=spec['series'], sha256=sha256(source.read_bytes()).hexdigest())
    write(project/path, spec)
    cmd += ['solution-check','demo','--contract',path]
    def snapshot():
        return {p:p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    before = snapshot()
    reports = []
    for lang in ['zh','en']:
        proc = subprocess.run(cmd+['--report-language',lang], cwd=project/'inputs', capture_output=True,
                              encoding='utf-8', check=True)
        reports.append(json.loads(proc.stdout))
    assert reports[0]['metrics'] == reports[1]['metrics']
    assert reports[0]['summary'] != reports[1]['summary'] and before == snapshot()
    data['values'][-1] += 1
    write(source, data)
    proc = subprocess.run(cmd, cwd=project, capture_output=True, encoding='utf-8')
    assert proc.returncode == 2 and 'STALE' in proc.stderr
