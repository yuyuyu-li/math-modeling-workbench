"""Actual subprocess workflows in isolated workspaces; fixture text is not a paper."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import pytest

ROOT=Path(__file__).resolve().parents[2]
SCRIPT=ROOT/'workbench/manage.py'


def command(root,cwd,*args,expected=0):
    proc=subprocess.run([sys.executable,'-X','utf8',str(SCRIPT),'--workspace',str(root),*args],
                        cwd=cwd,capture_output=True,text=True,encoding='utf-8')
    assert proc.returncode==expected,proc.stdout+proc.stderr
    return json.loads(proc.stdout if expected != 2 else proc.stderr)


@pytest.mark.parametrize('contest,year,working,submission,target',[
    ('cumcm',2026,'en','zh','en'), ('mcm-icm',2027,'zh','en','zh')])
def test_complete_cli_bilingual_registration_from_nested_directory(tmp_path,contest,year,working,submission,target):
    shutil.copytree(ROOT/'workbench/profiles',tmp_path/'workbench/profiles')
    command(tmp_path,tmp_path,'init','demo','--contest',contest,'--year',str(year),
            '--working-language',working,'--submission-language',submission,'--mode','practice')
    project=tmp_path/'projects/demo'
    nested=project/'paper'/submission
    output=project/'results/toy-output.json'
    output.write_text(json.dumps({'scenario':{'cost':12.3}}),encoding='utf-8')
    output_before=output.read_bytes()
    command(tmp_path,nested,'result-add','demo','--result-id','q1.cost','--source','results/toy-output.json',
            '--key','scenario','--key','cost','--unit','CNY','--scope','SYNTHETIC TEST ONLY')
    conf_path=project/'project.json'
    conf=json.loads(conf_path.read_text(encoding='utf-8'))
    conf['manuscript']['authoritative_source']=f'paper/{submission}/fixture.txt'
    conf_path.write_text(json.dumps(conf),encoding='utf-8')
    for lang in ['zh','en']:
        (project/f'paper/{lang}/fixture.txt').write_text(f'SYNTHETIC TEST ONLY {lang}: 12.3 CNY',encoding='utf-8')
    target_path=project/f'paper/{target}/fixture.txt'
    target_before=target_path.read_bytes()
    command(tmp_path,nested,'bind-translation','demo','--target',f'paper/{target}/fixture.txt',
            '--target-language',target,'--result-id','q1.cost')
    report=command(tmp_path,nested,'check','demo')[0]
    assert report['config_status']=='PENDING'
    assert report['languages']['working']==working and report['languages']['submission']==submission
    assert not any(x['level']=='ERROR' for x in report['issues'])
    assert 'TRANSLATION_REVIEW' in {x['code'] for x in report['issues']}
    assert report['full_compliance']=='NOT_VERIFIED'
    assert output.read_bytes()==output_before and target_path.read_bytes()==target_before
    # A genuine source change must be visible through the public CLI, without editing old review records.
    source_path=project/conf['manuscript']['authoritative_source']
    source_path.write_text('SYNTHETIC CHANGED SOURCE',encoding='utf-8')
    stale=command(tmp_path,nested,'check','demo',expected=1)[0]
    assert 'TRANSLATION_STALE' in {x['code'] for x in stale['issues']}
    assert command(tmp_path,nested,'discover')['unregistered_roots']==[]


def test_cli_rejects_unavailable_year_before_creation(tmp_path):
    shutil.copytree(ROOT/'workbench/profiles',tmp_path/'workbench/profiles')
    report=command(tmp_path,tmp_path,'init','future','--contest','mcm-icm','--year','2028',expected=2)
    assert '2028' in report['error'] and not (tmp_path/'projects/future').exists()


def test_default_workspace_resolves_from_script_when_cwd_is_nested(tmp_path):
    clone=tmp_path/'clone'
    shutil.copytree(ROOT/'workbench',clone/'workbench',ignore=shutil.ignore_patterns('__pycache__','registry.json'))
    nested=clone/'workbench/tests'
    script=clone/'workbench/manage.py'
    proc=subprocess.run([sys.executable,'-X','utf8',str(script),'list'],cwd=nested,
                        capture_output=True,text=True,encoding='utf-8')
    assert proc.returncode==0
    actual=json.loads(proc.stdout)
    expected={'schema_version':1,'projects':[]}
    assert actual==expected


def test_cli_reports_chinese_paths_with_non_utf8_stdout(tmp_path):
    """Windows CI can start with cp1252; Chinese filenames must not crash JSON output."""
    (tmp_path/'README.md').write_text('[说明](使用指南.md)\n[本机](work/笔记.md)\n', encoding='utf-8')
    (tmp_path/'使用指南.md').write_text('测试内容\n', encoding='utf-8')
    env = dict(os.environ, PYTHONIOENCODING='cp1252')
    proc = subprocess.run([sys.executable, '-X', 'utf8', str(SCRIPT), '--workspace', str(tmp_path), 'linkcheck'],
                          capture_output=True, env=env)
    assert proc.returncode == 0, proc.stderr.decode('utf-8', 'replace')
    report = json.loads(proc.stdout.decode('utf-8'))
    assert report['status'] == 'LINKCHECK_PASS' and '使用指南.md' in proc.stdout.decode('utf-8')


def test_cli_scientific_scenario_and_bad_input(tmp_path):
    shutil.copytree(ROOT/'workbench/profiles', tmp_path/'workbench/profiles')
    command(tmp_path, tmp_path, 'init', 'toy', '--contest', 'practice', '--year', '2027')
    project = tmp_path/'projects/toy'
    path = project/'inputs/订货 方案.json'
    shutil.copyfile(ROOT/'workbench/examples/scenarios/inventory.json', path)
    args = ['scenario-check', 'toy', '--spec', 'inputs/订货 方案.json']
    data = command(tmp_path, project, *args)
    assert data['best_order'] == 120 and data['savings'] == 10
    assert len(data['input_sha256']) == len(data['engine_sha256']) == 64
    path.write_text('{"seed":0,"seed":1}')
    assert 'Duplicate' in command(tmp_path, project, *args, expected=2)['error']
    assert 'inside' in command(tmp_path, project, *args[:-1], '../x', expected=2)['error']


def test_config_check_is_not_pdf_preflight(tmp_path):
    shutil.copytree(ROOT/'workbench/profiles', tmp_path/'workbench/profiles')
    command(tmp_path, tmp_path, 'init', 'paper', '--contest', 'mcm-icm', '--year', '2027')
    base = tmp_path/'projects/paper'
    path = base/'project.json'
    conf = json.loads(path.read_text(encoding='utf-8'))
    conf['deliverables'].update(solution='submission/0000000.pdf', control_number='0000000', ai_used='no')
    path.write_text(json.dumps(conf), encoding='utf-8')
    (base/'submission/0000000.pdf').write_bytes(b'invalid PDF')
    assert command(tmp_path, base, 'check', 'paper')[0]['config_status'] == 'PENDING'
    report = command(tmp_path, base, 'pdf-check', 'paper', expected=1)
    assert report['errors'] and not report['machine_checks_pass']
    assert report['full_compliance'] == 'NOT_VERIFIED'
    conf['contest']['year'] = 2028
    path.write_text(json.dumps(conf), encoding='utf-8')
    assert '2027' in command(tmp_path, base, 'pdf-check', 'paper', expected=2)['error']
