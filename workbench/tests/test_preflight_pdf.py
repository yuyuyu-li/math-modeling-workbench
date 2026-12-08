"""Synthetic PDF regression for the bundled preflight implementation."""
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path

import pytest
from matplotlib.figure import Figure
from matplotlib.backends.backend_pdf import PdfPages

ROOT = Path(__file__).resolve().parents[2]
spec = spec_from_file_location('preflight_pdf', ROOT/'skills/mcm-icm-preparation/scripts/preflight_pdf.py')
preflight = module_from_spec(spec)
spec.loader.exec_module(preflight)


def make_pdf(folder, pages, ai_page=None, heading='Report on Use of AI Tools',
             name='0000000.pdf', headers=True, size=12):
    path = folder/name
    with PdfPages(path) as pdf:
        for number in range(1, pages+1):
            figure = Figure(figsize=(8.27, 11.69))
            if headers:
                figure.text(.06, .97, f'Team # 0000000, Page {number} of {pages}', fontsize=12)
            text = heading if number == ai_page else 'Synthetic practice page.'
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
