from importlib.util import spec_from_file_location,module_from_spec
from pathlib import Path
import json
import shutil
import pytest

ROOT=Path(__file__).resolve().parents[2]
spec=spec_from_file_location('verify',ROOT/'workbench/verify.py')
verify=module_from_spec(spec)
spec.loader.exec_module(verify)


def fixture(root):
    (root/'workbench/tests').mkdir(parents=True)
    (root/'workbench/profiles').mkdir()
    (root/'workbench/manage.py').write_text('# synthetic version 1',encoding='utf-8')
    for p in ['skills/mcm-icm-preparation/scripts/preflight_pdf.py']:
        file=root/p; file.parent.mkdir(parents=True,exist_ok=True); file.write_text('# synthetic',encoding='utf-8')
    out=root/'evidence'; out.mkdir()
    xml=out/'behavior-tests.xml'
    xml.write_text('<testsuites><testsuite tests="1" failures="0" errors="0" skipped="0"/></testsuites>',encoding='utf-8')
    log=out/'test-command.log'; log.write_text('SYNTHETIC FIXTURE; not an actual execution',encoding='utf-8')
    versions=verify.version_hashes(root)
    record={'status':'PASS','exit_code':0,'command':['synthetic'],'scope':'evidence validator fixture only',
            'versions_before':versions,'versions_after':versions,'test_xml_sha256':verify.manage.digest(xml),
            'counts':{'tests':1,'failures':0,'errors':0,'skipped':0},'log_sha256':verify.manage.digest(log)}
    verify.manage.write_json(out/'test-run.json',record)
    return out


def test_old_unbound_junit_is_not_current_verification(tmp_path):
    out=tmp_path/'evidence'; out.mkdir(); (out/'behavior-tests.xml').write_text('<testsuites/>')
    assert verify.evidence_status(tmp_path,out)['status']=='NOT_VERIFIED'


def test_current_record_is_version_consistent(tmp_path):
    out=fixture(tmp_path)
    assert verify.evidence_status(tmp_path,out)['status']=='PASS'


def test_code_edit_cannot_inherit_previous_pass(tmp_path):
    out=fixture(tmp_path)
    (tmp_path/'workbench/manage.py').write_text('# changed',encoding='utf-8')
    assert verify.evidence_status(tmp_path,out)['status']=='STALE'


def test_xml_edit_cannot_reuse_record(tmp_path):
    out=fixture(tmp_path)
    (out/'behavior-tests.xml').write_text('<testsuites/>',encoding='utf-8')
    assert verify.evidence_status(tmp_path,out)['status']=='STALE'


def test_run_failure_cannot_be_renamed_success(tmp_path):
    out=fixture(tmp_path)
    p=out/'test-run.json'; data=verify.manage.read_json(p); data['exit_code']=1; verify.manage.write_json(p,data)
    assert verify.evidence_status(tmp_path,out)['status']=='FAIL'


def test_missing_command_log_is_unverified(tmp_path):
    out=fixture(tmp_path); (out/'test-command.log').unlink()
    assert verify.evidence_status(tmp_path,out)['status']=='STALE'


def test_running_record_is_incomplete_not_failed(tmp_path):
    out=fixture(tmp_path)
    p=out/'test-run.json'; record=verify.manage.read_json(p)
    record['status']='RUNNING'; record.pop('exit_code'); verify.manage.write_json(p,record)
    result=verify.evidence_status(tmp_path,out)
    assert result['status']=='INCOMPLETE' and result['recorded_status']=='RUNNING'


@pytest.mark.parametrize('relative',[
    'workbench/tests/nested/sample_test.py','workbench/tests/conftest.py',
    'pytest.ini','workbench/tests/fixtures/numbers.json',
    'workbench/examples/trial.json', 'workbench/requirements-optional.txt', '.github/workflows/ci.yml',
    'README.md', 'workbench/使用指南.md', 'utils/plot_style.py',
    'skills/cumcm-champion-workflow/SKILL.md',
    '.agents/skills/math-modeling/references/模型验证协议.md'])
def test_new_collected_or_fixture_file_invalidates_old_run(tmp_path,relative):
    out=fixture(tmp_path)
    path=tmp_path/relative; path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text('synthetic changed input',encoding='utf-8')
    assert verify.evidence_status(tmp_path,out)['status']=='STALE'
