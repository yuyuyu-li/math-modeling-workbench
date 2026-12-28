"""Exercise the generic evidence CLI with independent, handwritten records and no PDF."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

WORKBENCH = Path(__file__).resolve().parents[1]
SPEC = 'results/证据 spec.json'
LEDGER = 'results/history/first.json'
SOURCE = 'results/output.json'
PAPER = 'paper/en/report.md'
FIGURE = 'figures/en/orders.svg'
TABLE = 'results/metrics.csv'
PLAN = 'inputs/plan.json'
INPUT = 'inputs/raw/inventory.json'
CODE = 'src/compute.py'
FREEZE = ('evidence-freeze', 'demo', '--spec', SPEC, '--output', LEDGER)
CHECK = ('evidence-check', 'demo', '--ledger', LEDGER)


def cli(root, *args, expected=0):
    process = subprocess.run(
        [sys.executable, '-X', 'utf8', WORKBENCH / 'manage.py', '--workspace', root, *args],
        cwd=root, capture_output=True, encoding='utf-8',
    )
    assert process.returncode == expected, process.stdout + process.stderr
    return json.loads(process.stderr if expected == 2 else process.stdout)


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def project(tmp_path):
    shutil.copytree(WORKBENCH / 'profiles', tmp_path / 'workbench/profiles')
    cli(tmp_path, 'init', 'demo', '--contest', 'practice', '--year', '2027', '--submission-language', 'en')
    base = tmp_path / 'projects/demo'
    config = json.loads((base / 'project.json').read_text(encoding='utf-8'))
    config['manuscript']['authoritative_source'] = PAPER
    save(base / 'project.json', config)
    for name in (PLAN, INPUT):
        shutil.copyfile(WORKBENCH / 'examples/scenarios' / Path(name).name, base / name)

    # Neither freeze nor check should execute user code.
    (base / CODE).write_text("raise AssertionError('fixture should never run')\n", encoding='utf-8')
    (base / TABLE).write_text('order,loss,saving\n120,31,10\n140,41,0\n', encoding='utf-8')
    (base / FIGURE).write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50">'
        '<path d="M10 19 L90 9" stroke="green"/></svg>', encoding='utf-8')
    (base / PAPER).write_text(
        '# Summary\n\nOrder 120 units. Loss is 31.00 USD. Savings are 10.00 USD.\n'
        'Service target 140 units. Service cost 41.00 USD.\n\n'
        '![Expected losses](../../figures/en/orders.svg)\n\n'
        '# Conclusion\n\nChoose 120 units. Daily loss 31.00 USD. Daily saving 10.00 USD.\n'
        'For service choose 140 units. Revised cost 41.00 USD.\n', encoding='utf-8')
    # CSV data rows are numbered from 1. Labels and anchors are independent of the renderer.
    records = [
        ('best_order', 120, 'units', 1, 'order', 'Order', 'Choose'),
        ('best_cost', 31, 'USD', 1, 'loss', 'Loss is', 'Daily loss'),
        ('savings', 10, 'USD', 1, 'saving', 'Savings are', 'Daily saving'),
        ('service_order', 140, 'units', 2, 'order', 'Service target', 'For service choose'),
        ('service_cost', 41, 'USD', 2, 'loss', 'Service cost', 'Revised cost'),
    ]
    save(base / SOURCE, {row[0]: row[1] for row in records})
    results, claims = [], {}
    for rid, value, unit, row, column, summary, conclusion in records:
        results.append(dict(id=rid, value=str(value), unit=unit, scope='synthetic CLI test',
                            source=SOURCE, source_sha256=sha(base / SOURCE),
                            source_key=[rid], verification='PROVIDED'))
        claims[rid] = dict(row=row, column=column, places=2 if unit == 'USD' else 0,
                           summary=dict(anchor=summary, page=1),
                           conclusion=dict(anchor=conclusion, page=2))
    save(base / 'results/claims.json', dict(schema_version=1, results=results))
    save(base / SPEC, dict(schema_version=1, plan=PLAN, command='python src/compute.py',
                           environment={'source': 'handwritten test fixture'}, seed=2027,
                           parameters={'trials': 20000}, code=[CODE], table=TABLE, figure=FIGURE,
                           claims=claims))
    return base


def test_freeze_and_recheck_are_non_destructive(tmp_path, project):
    original = {p: sha(p) for p in project.rglob('*') if p.is_file()}
    frozen = cli(tmp_path, *FREEZE)
    ledger = project / LEDGER
    versions = {name: sha(project / name) for name in
                (SPEC, PLAN, INPUT, CODE, SOURCE, TABLE, FIGURE, PAPER, 'results/claims.json')}
    assert json.loads(ledger.read_text(encoding='utf-8')) == dict(schema_version=1, spec=SPEC, sha256=versions)
    assert frozen['status'] == 'CHECKS_PASS' and frozen['ledger_sha256'] == sha(ledger)
    report = cli(tmp_path, *CHECK)
    assert report['status'] == 'CHECKS_PASS' and report['full_compliance'] == 'NOT_VERIFIED'
    assert len(report['checks']) == 10 and {c['path'] for c in report['checks']} == {PAPER}
    assert {c['section'] for c in report['checks']} == {'summary', 'conclusion'}
    assert cli(tmp_path, *CHECK) == report
    assert cli(tmp_path, *FREEZE, expected=2)['error']
    assert sha(ledger) == frozen['ledger_sha256']
    assert all(sha(path) == digest for path, digest in original.items())


@pytest.mark.parametrize(('name', 'before', 'after'), [
    (SPEC, '2027', '2030'),              # seed only, unchanged numeric results
    (INPUT, '20000', '10000'),
    (CODE, 'fixture', 'changed'),
    (PAPER, 'Expected losses', 'Revised label'),
    (FIGURE, 'green', 'blue'),
    (TABLE, '140,41,0', '140,41,1'),    # even an unselected cell changes the version
    (SOURCE, '"best_order": 120', '"best_order": 100'),
])
def test_stale_artifact_cannot_reuse_frozen_ledger(tmp_path, project, name, before, after):
    frozen = cli(tmp_path, *FREEZE)
    artifact = project / name
    data = artifact.read_bytes()
    assert before.encode() in data
    artifact.write_bytes(data.replace(before.encode(), after.encode(), 1))
    report = cli(tmp_path, *CHECK, expected=1)
    assert report['status'] == 'FAIL' and any(i.get('path') == name for i in report['issues'])
    assert sha(project / LEDGER) == frozen['ledger_sha256']


@pytest.mark.parametrize(('name', 'before', 'after', 'code', 'metric', 'location'), [
    (PAPER, 'Loss is 31.00 USD', 'Loss is 31.00 EUR', 'VALUE_OR_UNIT', 'best_cost', {'section': 'summary'}),
    (PAPER, 'Daily saving 10.00', 'Daily saving 11.00', 'VALUE_OR_UNIT', 'savings', {'section': 'conclusion'}),
    (PAPER, 'Revised cost', 'Revised cost Revised cost', 'ANCHOR_COUNT', 'service_cost', {'found': 2}),
    (TABLE, '140,41,0', '140,42,0', 'TABLE_VALUE', 'service_cost', {'row': 2, 'column': 'loss'}),
])
def test_freeze_locates_disagreement_before_writing(tmp_path, project, name, before, after, code, metric, location):
    path = project / name
    path.write_text(path.read_text(encoding='utf-8').replace(before, after), encoding='utf-8')
    report = cli(tmp_path, *FREEZE, expected=1)
    issue = next(i for i in report['issues'] if i['code'] == code and i['metric'] == metric)
    assert issue['path'] == name and location.items() <= issue.items()
    assert not (project / LEDGER).exists()


def test_freeze_refuses_outside_project(tmp_path, project):
    assert cli(tmp_path, *FREEZE[:-1], '../outside.json', expected=2)['error']
    assert not (project.parent / 'outside.json').exists()


@pytest.mark.parametrize(('name', 'bad_content', 'code'), [
    (FIGURE, '<svg/>', 'FIGURE_FORMAT'),
    (TABLE, 'order,loss,saving\n120,"31,10\n', 'TABLE_READ'),
    (PAPER, 'orders-elsewhere.svg', 'FIGURE_LINK'),
])
def test_freeze_rejects_bad_figure_or_csv(tmp_path, project, name, bad_content, code):
    path = project / name
    if name == PAPER:
        bad_content = path.read_text(encoding='utf-8').replace('orders.svg', bad_content)
    path.write_text(bad_content, encoding='utf-8')
    report = cli(tmp_path, *FREEZE, expected=1)
    assert any(issue['code'] == code and issue['path'] == name for issue in report['issues'])
    assert not (project / LEDGER).exists()
