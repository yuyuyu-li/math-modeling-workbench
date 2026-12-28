"""Real CLI, isolated projects, two PDF exports and versioned recovery."""
from hashlib import sha256
from importlib.util import find_spec
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

WB = Path(__file__).resolve().parents[1]
EXPECTED = {'best_order': '120 units', 'best_cost': '31.00 USD', 'savings': '10.00 USD',
            'service_order': '140 units', 'service_cost': '41.00 USD'}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def snapshot(root):
    return {p.relative_to(root): (p.stat().st_mtime_ns, sha256(p.read_bytes()).hexdigest())
            for p in root.rglob('*') if p.is_file()}


@pytest.fixture
def cli(tmp_path):
    shutil.copytree(WB / 'profiles', tmp_path / 'workbench/profiles')

    def invoke(*args, expected=0, stdlib=False):
        env = dict(os.environ, MPLBACKEND='Agg')
        env.pop('PYTHONPATH', None)
        cmd = [sys.executable, '-X', 'utf8']
        if stdlib:
            cmd.append('-S')
        proc = subprocess.run([*cmd, str(WB / 'manage.py'), '--workspace', str(tmp_path), *args],
                              cwd=tmp_path, env=env, capture_output=True, encoding='utf-8',
                              timeout=90)
        assert proc.returncode == expected, proc.stdout + proc.stderr
        return json.loads(proc.stderr if expected == 2 else proc.stdout)

    return invoke


def test_no_adoption_or_creation_on_misuse(cli, tmp_path):
    initial = snapshot(tmp_path)
    cli('practice', 'demo', '--status', expected=2)
    for version in ('v0', 'v01', 'v-1', '../v2', 'v1000000'):
        cli('practice', 'demo', '--run', version, '--through', 'solve', expected=2)
    assert snapshot(tmp_path) == initial and not (tmp_path / 'projects').exists()
    for mode in ('live', 'practice'):
        cli('init', mode, '--contest', 'mcm-icm', '--year', '2027', '--mode', mode)
        paper = tmp_path / 'projects' / mode / 'paper/en/own.md'
        paper.write_text('User manuscript', encoding='utf-8')
        before = snapshot(tmp_path)
        cli('practice', mode, '--through', 'solve', expected=2)
        assert snapshot(tmp_path) == before


def test_solve_with_standard_library_and_detect_stale_input(cli, tmp_path):
    project = tmp_path / 'projects/shop'
    partial = cli('practice', 'shop', '--through', 'solve', stdlib=True)
    assert partial['status'] == 'IN_PROGRESS' and partial['completed'] == ['solve']
    assert partial['next_action'] == 'paper'
    assert {'output', 'table', 'registry'} <= partial['files'].keys()
    assert 'pdf' not in partial['files'] and 'ledger' not in partial['files']
    result = read(project / 'results/v1/inventory.json')
    assert (result['seed'], result['trials'], result['best_order'], result['service_order']) == (
        2027, 20000, 120, 140)
    assert result['savings'] == 10
    assert cli('plan-check', 'shop', stdlib=True)['status'] == 'CHECKS_PASS'
    before = snapshot(tmp_path)
    info = cli('practice', 'shop', '--status', stdlib=True)
    assert info['completed'] == ['solve'] and snapshot(tmp_path) == before
    source = project / 'inputs/raw/inventory.json'
    original = source.read_bytes()
    source.write_bytes(original + b' ')
    stale = snapshot(tmp_path)
    error = cli('practice', 'shop', '--through', 'solve', stdlib=True, expected=1)
    assert error['status'] == 'FAIL' and 'inputs/raw/inventory.json' in error['stale']
    assert snapshot(tmp_path) == stale
    source.write_bytes(original)
    assert cli('practice', 'shop', '--status')['status'] == 'IN_PROGRESS'


def check_export(cli, project, files):
    assert all((project / p).stat().st_size for p in files.values())
    pdf_bytes = (project / 'submission/v1/0000000.pdf').read_bytes()
    assert pdf_bytes.startswith(b'%PDF-')
    pdf = cli('pdf-check', 'shop', '--ai-tool', 'Codex')
    assert pdf['status'] == 'CHECKS_PASS' and pdf['full_compliance'] == 'NOT_VERIFIED'
    assert (pdf['total_pages'], pdf['solution_pages'], pdf['ai_heading_pages']) == (4, 3, [4])
    assert pdf['ai_tool_pages']['Codex'] == {
        'solution before references': [3], 'references': [3], 'AI report': [4]}
    assert pdf['sha256'] == sha256(pdf_bytes).hexdigest()
    assert read(project / files['preflight'])['sha256'] == pdf['sha256']
    proof = cli('evidence-check', 'shop')
    assert proof['status'] == 'CHECKS_PASS' and proof['full_compliance'] == 'NOT_VERIFIED'
    assert proof['sha256'][files['pdf']] == pdf['sha256']
    assert len(proof['checks']) == 20
    assert {(c['metric'], c['section'], c['path'], c.get('page'), c['expected'])
            for c in proof['checks']} == {
        (metric, section, files[artifact], page if artifact == 'pdf' else None, expected)
        for metric, expected in EXPECTED.items()
        for section, page in [('summary', 1), ('conclusion', 3)]
        for artifact in ('manuscript', 'pdf')}
    assert all(c['line'] > 0 for c in proof['checks'])
    assert cli('check', 'shop')[0]['full_compliance'] == 'NOT_VERIFIED'


@pytest.mark.skipif(any(find_spec(pkg) is None for pkg in ('matplotlib', 'pdfplumber')),
                    reason='Real practice exports require matplotlib and pdfplumber')
def test_export_evidence_and_version_recovery(cli, tmp_path):
    project = tmp_path / 'projects/shop'
    # Disabling site-packages interrupts the run after solving. Restore and resume.
    error = cli('practice', 'shop', stdlib=True, expected=2)
    assert 'matplotlib' in error['error'] and 'requirements-optional' in error['error']
    assert cli('practice', 'shop', '--status')['completed'] == ['solve']
    assert not (project / 'paper/en/v1/inventory.md').exists()
    solved = snapshot(project / 'results/v1')
    complete = cli('practice', 'shop')
    assert snapshot(project / 'results/v1') == solved
    assert complete['status'] == 'PRACTICE_CHECKED'
    assert complete['completed'] == ['solve', 'paper', 'pdf', 'verify']
    assert complete['full_compliance'] == 'NOT_VERIFIED'
    assert complete['submission'] == 'NOT_SUBMITTED'
    files = complete['files']
    check_export(cli, project, files)

    before = snapshot(tmp_path)
    assert cli('practice', 'shop', '--status')['status'] == 'PRACTICE_CHECKED'
    assert snapshot(tmp_path) == before
    assert cli('practice', 'shop')['status'] == 'PRACTICE_CHECKED'
    assert snapshot(tmp_path) == before
    selected = read(project / 'project.json')['manuscript']['authoritative_source']
    assert selected == files['manuscript']
    v2 = cli('practice', 'shop', '--run', 'v2', '--through', 'solve')
    assert v2['completed'] == ['solve'] and v2['files']['output'] != files['output']
    assert read(project / 'project.json')['manuscript']['authoritative_source'] == selected
    v2 = cli('practice', 'shop', '--run', 'v2')
    assert v2['status'] == 'PRACTICE_CHECKED'
    assert read(project / 'project.json')['manuscript']['authoritative_source'] == v2['files']['manuscript']
    assert cli('evidence-check', 'shop')['status'] == 'CHECKS_PASS'
    assert cli('practice', 'shop', '--run', 'v1', '--status')['status'] == 'PRACTICE_CHECKED'
    after = snapshot(tmp_path)
    for path in files.values():
        key = Path('projects/shop') / path
        assert before[key] == after[key]

    # Tampering with a previous run must fail even after a later run is active.
    (project / files['table']).write_text('edited', encoding='utf-8')
    (project / files['figure']).unlink()
    stale = snapshot(tmp_path)
    for flags in (['--status'], []):
        error = cli('practice', 'shop', '--run', 'v1', *flags, expected=1)
        assert error['status'] == 'FAIL' and {files['table'], files['figure']} <= set(error['stale'])
    assert cli('practice', 'shop', '--run', 'v2', '--status')['status'] == 'PRACTICE_CHECKED'
    assert snapshot(tmp_path) == stale


def test_incomplete_checkpoint_and_user_edits_are_not_overwritten(cli, tmp_path):
    project = tmp_path / 'projects/shop'
    cli('practice', 'shop', '--through', 'solve', stdlib=True)
    checkpoint = project / 'workflow_control/v1/checkpoint.json'
    original = checkpoint.read_bytes()
    record = read(checkpoint)
    del record['sha256']['results/v1/claims.json']
    checkpoint.write_text(json.dumps(record), encoding='utf-8')
    damaged = snapshot(tmp_path)
    cli('practice', 'shop', '--through', 'solve', stdlib=True, expected=2)
    assert snapshot(tmp_path) == damaged

    checkpoint.write_bytes(original)
    config_path = project / 'project.json'
    config = read(config_path)
    config['manuscript']['authoritative_source'] = 'paper/en/user.md'
    (project / 'paper/en/user.md').write_text('Preserve my work', encoding='utf-8')
    config_path.write_text(json.dumps(config), encoding='utf-8')
    customized = snapshot(tmp_path)
    cli('practice', 'shop', '--run', 'v2', '--through', 'solve', stdlib=True, expected=2)
    assert snapshot(tmp_path) == customized
