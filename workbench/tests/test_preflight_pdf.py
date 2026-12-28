"""Synthetic PDF regression for the bundled preflight implementation."""
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
import hashlib
import json
import subprocess
import sys

import pytest
from matplotlib.figure import Figure
from matplotlib.backends.backend_pdf import PdfPages

ROOT = Path(__file__).resolve().parents[2]
spec = spec_from_file_location('preflight_pdf', ROOT/'skills/mcm-icm-preparation/scripts/preflight_pdf.py')
preflight = module_from_spec(spec)
spec.loader.exec_module(preflight)


def make_pdf(folder, pages, ai_page=None, heading='Report on Use of AI Tools',
             name='0000000.pdf', headers=True, size=12, overrides=None):
    path = folder/name
    with PdfPages(path) as pdf:
        for number in range(1, pages+1):
            figure = Figure(figsize=(8.27, 11.69))
            if headers:
                figure.text(.06, .97, f'Team # 0000000, Page {number} of {pages}', fontsize=12)
            text = 'A synthetic estimate [1].'
            if number == 1:
                text = '2027 MCM/ICM Summary Sheet\nThe synthetic route saved one minute.'
            if number == 2 and ai_page:
                text = 'We used ExampleAI for translation [1].'
            if number == (ai_page or pages + 1) - 1:
                text += '\nReferences\n[1] ' + ('ExampleAI translation software.' if ai_page else 'Synthetic data.')
            if number == ai_page:
                text = heading + '\nExampleAI translated the draft into English.'
            if number in (overrides or {}):
                text = overrides[number]
            if text:
                figure.text(.06, .90, text, fontsize=size)
            pdf.savefig(figure)
    return path


def test_solution_page_limit(tmp_path):
    valid = preflight.inspect_pdf(make_pdf(tmp_path, 25), '0000000', 'no')
    assert valid['machine_checks_pass'] and valid['full_compliance'] == 'NOT_VERIFIED'
    assert valid['manual_review_required']
    assert not preflight.inspect_pdf(make_pdf(tmp_path, 26), '0000000', 'no')['machine_checks_pass']


@pytest.mark.parametrize('heading', ['Report on Use of AI', 'Report on Use of AI Tools'])
def test_trailing_ai_report(tmp_path, heading):
    result = preflight.inspect_pdf(make_pdf(tmp_path, 28, 26, heading), '0000000', 'yes', 26)
    assert result['machine_checks_pass'] and result['solution_pages'] == 25


def test_short_solution_report(tmp_path):
    result = preflight.inspect_pdf(make_pdf(tmp_path, 5, 4), '0000000', 'yes', 4)
    assert result['machine_checks_pass'] and result['solution_pages'] == 3


@pytest.mark.parametrize('boundary', [None, 1, 30])
def test_invalid_ai_boundary(tmp_path, boundary):
    assert not preflight.inspect_pdf(make_pdf(tmp_path, 26, 26), '0000000', 'yes', boundary)['machine_checks_pass']


def test_incidental_report_mention(tmp_path):
    path = make_pdf(tmp_path, 26, 26, 'We discuss Report on Use of AI Tools in the next section.')
    assert not preflight.inspect_pdf(path, '0000000', 'yes', 26)['machine_checks_pass']


def test_no_ai_conflicts_with_report(tmp_path):
    assert not preflight.inspect_pdf(make_pdf(tmp_path, 5, 4), '0000000', 'no')['machine_checks_pass']


def test_filename(tmp_path):
    assert not preflight.inspect_pdf(make_pdf(tmp_path, 1, name='other.pdf'), '0000000', 'no')['machine_checks_pass']


def test_manual_header_and_font_checks(tmp_path):
    result = preflight.inspect_pdf(make_pdf(tmp_path, 1, headers=False, size=10), '0000000', 'no')
    assert result['header_manual_check_pages'] == [1] and result['small_font_manual_checks']


def test_malformed_and_missing_pdf(tmp_path):
    path = tmp_path/'0000000.pdf'
    path.write_bytes(b'not a pdf')
    assert not preflight.inspect_pdf(path, '0000000', 'no')['machine_checks_pass']
    assert not preflight.inspect_pdf(tmp_path/'missing.pdf', '0000000', 'no')['machine_checks_pass']


def test_size_boundary(tmp_path):
    path = make_pdf(tmp_path, 1)
    with path.open('ab') as stream:
        stream.write(b' '*(25_000_000-path.stat().st_size))
    assert not preflight.inspect_pdf(path, '0000000', 'no')['machine_checks_pass']


@pytest.mark.parametrize(('page', 'text', 'message'), [
    (1, 'This paper discusses a Summary Sheet.\nNo abstract here.', 'Page 1: missing Summary'),
    (1, 'Summary\nReferences\n[1] A paper.', 'no readable summary'),
    (1, 'Summary Sheet', 'no readable summary'),
    (2, 'Summary (continued)\nMore summary.', 'Page 2: summary'),
    (2, '', 'Page 2: no extractable content'),
    (3, 'References\n[1] TODO', 'no readable references'),
    (3, 'References can be found online.', 'missing recognizable References'),
    (3, 'References\nAppendix A\nSupplementary notes.', 'no readable references'),
])
def test_missing_sections(tmp_path, page, text, message):
    pdf = make_pdf(tmp_path, 3, overrides={page: text})
    report = preflight.inspect_pdf(pdf, '0000000', 'no')
    assert not report['machine_checks_pass']
    assert any(message in e for e in report['errors'])


@pytest.mark.parametrize('boundary', [
    'Contents\nReport on Use of AI\nConclusions',
    'References\nReport on Use of AI Tools\nOne remaining page',
    'Report on Use of AI',
    'Report on Use of AI Tools\nQuery: <insert original prompt>',
    'Report on Use of AI\nExampleAI translated the paper.\nAppendix A',
])
def test_unproven_boundary_does_not_shorten_solution(tmp_path, boundary):
    pdf = make_pdf(tmp_path, 4, ai_page=4, overrides={4: boundary})
    report = preflight.inspect_pdf(pdf, '0000000', 'yes', 4)
    assert not report['machine_checks_pass']
    assert report['solution_pages'] == 4


def test_contents_mention_does_not_mask_real_heading(tmp_path):
    path = make_pdf(tmp_path, 5, ai_page=5, overrides={2: 'Contents\nReport on Use of AI\nOther material'})
    report = preflight.inspect_pdf(path, '0000000', 'yes', 5)
    assert report['machine_checks_pass']
    assert report['ai_heading_pages'] == [5] and report['references_page'] == 4
    assert any('--ai-tool' in w for w in report['warnings'])


def test_ambiguous_boundary_and_undeclared_ai(tmp_path):
    path = make_pdf(tmp_path, 5, ai_page=5, overrides={2: 'Report on Use of AI\nExampleAI'})
    report = preflight.inspect_pdf(path, '0000000', 'yes', 5)
    assert not report['machine_checks_pass'] and report['solution_pages'] == 5
    assert report['ai_heading_pages'] == [2, 5]
    for ai_used, start in [('unknown', None), ('yes', True), ('yes', 5.0), ('no', 5)]:
        assert not preflight.inspect_pdf(path, '0000000', ai_used, start)['machine_checks_pass']


@pytest.mark.parametrize(('page', 'text', 'where'), [
    (2, 'A measured outcome [1].', 'solution before references'),
    (3, '4. Bibliography\n[1] A book on transport.', 'references'),
    (4, 'Report on Use of AI\nAn unspecified tool was used.', 'AI report'),
])
def test_tool_declaration_placement(tmp_path, page, text, where):
    path = make_pdf(tmp_path, 4, 4, overrides={page: text})
    result = preflight.inspect_pdf(path, '0000000', 'yes', 4, ai_tools=['ExampleAI'])
    assert not result['machine_checks_pass']
    assert result['ai_tool_pages']['ExampleAI'][where] == []
    assert any(where in e for e in result['errors'])


def test_missing_reader_is_unverified(tmp_path, monkeypatch):
    path = make_pdf(tmp_path, 3)
    monkeypatch.setitem(sys.modules, 'pdfplumber', None)
    report = preflight.inspect_pdf(path, '0000000', 'no')
    assert not report['machine_checks_pass'] and 'pip install pdfplumber' in report['errors'][0]


def test_wrong_contest_profile_rejected(tmp_path, monkeypatch):
    profile = tmp_path / 'wrong.json'
    profile.write_text('{"id":"cumcm-2026","contest":"cumcm","year":2026}', encoding='utf-8')
    monkeypatch.setattr(preflight, 'PROFILE', profile)
    report = preflight.inspect_pdf(make_pdf(tmp_path, 3), '0000000', 'no')
    assert not report['machine_checks_pass'] and '2027 COMAP' in report['errors'][0]


def test_cli_inspects_identical_bytes_and_protects_input(tmp_path):
    folder = tmp_path / '示例 paper'
    folder.mkdir()
    pdf = make_pdf(folder, 4, 4)
    before = hashlib.sha256(pdf.read_bytes()).hexdigest()
    output = tmp_path / 'work' / 'preflight.json'
    command = [sys.executable, '-X', 'utf8', preflight.__file__, pdf, '--control-number', '0000000',
               '--ai-used', 'yes', '--ai-report-start', '4', '--ai-tool', 'ExampleAI', '--output', output]
    proc = subprocess.run(command, capture_output=True, encoding='utf-8')
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    report = json.loads(output.read_text(encoding='utf-8'))
    assert report['sha256'] == before
    assert report['profile_sha256'] == hashlib.sha256(preflight.PROFILE.read_bytes()).hexdigest()
    assert report['full_compliance'] == 'NOT_VERIFIED'
    assert report['ai_tool_pages']['ExampleAI'] == {
        'solution before references': [2], 'references': [3], 'AI report': [4]}
    failed = subprocess.run(command + ['--ai-tool', 'UnlistedAI'], capture_output=True, encoding='utf-8')
    assert failed.returncode == 1 and not json.loads(failed.stdout)['machine_checks_pass']
    blocked = subprocess.run(command[:-1] + [pdf], capture_output=True)
    assert blocked.returncode == 2 and hashlib.sha256(pdf.read_bytes()).hexdigest() == before
