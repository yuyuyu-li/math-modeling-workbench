"""Relative-link checks for the workbench's own documents."""
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
import json
import subprocess
import sys

import pytest

BASE = Path(__file__).resolve().parents[2]
SCRIPT = BASE / 'workbench/manage.py'
spec = spec_from_file_location('manage', SCRIPT)
wb = module_from_spec(spec)
spec.loader.exec_module(wb)


def test_current_entry_documents_have_no_broken_links():
    report = wb.linkcheck(BASE)
    assert report['missing'] == []
    assert report['status'] == 'LINKCHECK_PASS'
    assert report['files'] >= 3 and report['links'] > 0


def test_broken_relative_link_fails_the_check(tmp_path):
    (tmp_path / 'README.md').write_text('[gone](docs/missing.md)\n', encoding='utf-8')
    report = wb.linkcheck(tmp_path)
    assert report['status'] == 'LINKCHECK_FAIL'
    assert report['missing'] == [{'doc': 'README.md', 'target': 'docs/missing.md'}]


def test_author_local_paths_are_reported_separately(tmp_path):
    (tmp_path / 'README.md').write_text('[local](work/notes.md)\n[project](projects/demo)\n', encoding='utf-8')
    report = wb.linkcheck(tmp_path)
    assert report['missing'] == []
    assert {item['target'] for item in report['local_only']} == {'work/notes.md', 'projects/demo'}
    assert report['status'] == 'LINKCHECK_PASS'


def test_existing_links_notation_and_external_urls_are_not_failures(tmp_path):
    (tmp_path / 'target.md').write_text('x\n', encoding='utf-8')
    (tmp_path / 'README.md').write_text(
        '[ok](target.md)\n[web](https://example.com/a.md)\n[mail](mailto:a@example.com)\n'
        '记号 $x-x_0$ 与 [n](x-x_0) 都不是路径\n', encoding='utf-8')
    report = wb.linkcheck(tmp_path)
    assert report['missing'] == []
    assert report['links'] == 1


def test_explicit_path_limits_the_scope(tmp_path):
    (tmp_path / 'docs').mkdir()
    (tmp_path / 'docs/a.md').write_text('[bad](gone.md)\n', encoding='utf-8')
    (tmp_path / 'README.md').write_text('[bad](gone.md)\n', encoding='utf-8')
    assert wb.linkcheck(tmp_path, ['docs'])['missing'] == [{'doc': 'docs/a.md', 'target': 'gone.md'}]


def test_unknown_scope_is_an_error_not_a_silent_pass(tmp_path):
    with pytest.raises(ValueError):
        wb.linkcheck(tmp_path, ['no-such-dir'])


def test_cli_exit_code_follows_missing_links(tmp_path):
    (tmp_path / 'README.md').write_text('[bad](gone.md)\n', encoding='utf-8')
    proc = subprocess.run([sys.executable, '-X', 'utf8', str(SCRIPT), '--workspace', str(tmp_path), 'linkcheck'],
                          capture_output=True, text=True, encoding='utf-8')
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert json.loads(proc.stdout)['status'] == 'LINKCHECK_FAIL'
