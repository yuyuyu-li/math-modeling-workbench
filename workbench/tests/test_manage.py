from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
import json
import shutil
import pytest

BASE = Path(__file__).resolve().parents[2]
spec = spec_from_file_location('manage', BASE/'workbench/manage.py')
wb = module_from_spec(spec)
spec.loader.exec_module(wb)


@pytest.fixture
def workspace(tmp_path):
    shutil.copytree(BASE/'workbench/profiles', tmp_path/'workbench/profiles')
    return tmp_path


def setup_project(root, contest='practice', year=2026, work='zh', submit=None):
    wb.init_project(root,'sample',contest,year,work,submit,'practice')
    return root/'projects/sample'


def load(base):
    return wb.read_json(base/'project.json')


def save(base,c):
    wb.write_json(base/'project.json',c)


def codes(root):
    return {i['code'] for i in wb.check_project(root,'sample')['issues']}


@pytest.mark.parametrize('contest,year,work,submit',[
    ('cumcm',2026,'zh','zh'),('cumcm',2026,'en','zh'),
    ('mcm-icm',2027,'zh','en'),('mcm-icm',2027,'en','en'),
    ('practice',2026,'en','en'),('practice',2026,'zh','zh')])
def test_language_contest_matrix(workspace,contest,year,work,submit):
    base=setup_project(workspace,contest,year,work,submit)
    c=load(base)
    assert c['languages']=={'enabled':['zh','en'],'working':work,'submission':submit}
    report=wb.check_project(workspace,'sample')
    assert report['config_status']=='PENDING' and report['full_compliance']=='NOT_VERIFIED'
    assert not list((base/'paper/en').glob('*'))


def test_mcm_chinese_submission_rejected_without_mutation(workspace):
    with pytest.raises(ValueError): setup_project(workspace,'mcm-icm',2027,submit='zh')
    assert not (workspace/'projects/sample').exists()


def test_wrong_year_not_borrowed(workspace):
    with pytest.raises(ValueError): setup_project(workspace,'cumcm',2027)
    assert not (workspace/'projects').exists()


def test_existing_project_not_overwritten(workspace):
    base=setup_project(workspace)
    (base/'inputs/raw/original.csv').write_bytes(b'original-data')
    before=(base/'project.json').read_bytes()
    with pytest.raises(ValueError): setup_project(workspace)
    assert (base/'project.json').read_bytes()==before
    assert (base/'inputs/raw/original.csv').read_bytes()==b'original-data'


@pytest.mark.parametrize('bad',['../escape','UPPER','x/y','.', 'x'*65])
def test_bad_project_ids(workspace,bad):
    with pytest.raises(ValueError): wb.init_project(workspace,bad,'practice',2026)


def test_discovery_excludes_backups_and_research(workspace):
    setup_project(workspace)
    for path in ['恢复备份_test/a','历史对话导入/a','work/research','tmp_testing']:
        wb.write_json(workspace/path/'workflow_control/state.json',{})
    report=wb.discover(workspace)
    assert report['discovered_roots']==['projects/sample']
    assert not report['unregistered_roots']


def test_escaping_paths_rejected(workspace):
    base=setup_project(workspace)
    c=load(base); c['paths']['result_contract']='../../../secret.json'; save(base,c)
    assert {'PATH','RESULT_CONTRACT'}.issubset(codes(workspace))


def test_verified_rules_require_evidence(workspace):
    base=setup_project(workspace)
    c=load(base); c['rules']['status']='VERIFIED'; save(base,c)
    assert 'RULE_EVIDENCE' in codes(workspace)


def test_modified_rule_snapshot_detected(workspace):
    base=setup_project(workspace)
    p=base/'references/rule.txt'; p.write_text('original',encoding='utf-8')
    c=load(base); c['rules'].update(status='VERIFIED',reviewed_at='2026-11-23',evidence=[
        {'path':'references/rule.txt','url':'https://official.example/rule','sha256':wb.digest(p)}]); save(base,c)
    assert 'RULE_EVIDENCE' not in codes(workspace)
    p.write_text('changed',encoding='utf-8')
    assert 'RULE_EVIDENCE' in codes(workspace)


def make_bilingual(base):
    c=load(base)
    source=base/'results/computed.csv'; source.write_text('cost\n12.30\n',encoding='utf-8')
    contract=base/'results/claims.json'
    wb.write_json(contract,{'results':[{'id':'q1.cost','value':'12.30','unit':'CNY','scope':'toy test only',
          'source':'results/computed.csv','source_sha256':wb.digest(source),'verification':'VERIFIED'}]})
    for lang in ['zh','en']:
        (base/f'paper/{lang}/main.txt').write_text('test-result 12.30 CNY',encoding='utf-8')
    c['manuscript']['authoritative_source']='paper/zh/main.txt'; save(base,c)
    trans={'source_language':'zh','source_path':'paper/zh/main.txt',
           'source_sha256':wb.digest(base/'paper/zh/main.txt'), 'target_language':'en',
           'target_path':'paper/en/main.txt','target_sha256':wb.digest(base/'paper/en/main.txt'),
           'result_contract_sha256':wb.digest(contract), 'result_ids':['q1.cost'],
           'review_status':'HUMAN_REVIEW_PENDING'}
    wb.write_json(base/'paper/translations.json',{'artifacts':[trans]})


def test_translation_hash_not_semantic_clearance(workspace):
    base=setup_project(workspace); make_bilingual(base)
    found=codes(workspace)
    assert 'TRANSLATION_REVIEW' in found
    assert 'TRANSLATION_STALE' not in found


@pytest.mark.parametrize('relative',['paper/zh/main.txt','paper/en/main.txt','results/claims.json'])
def test_either_language_or_result_contract_change_invalidates(workspace,relative):
    base=setup_project(workspace); make_bilingual(base)
    path=base/relative
    if path.suffix=='.json':
        c=wb.read_json(path); c['results'][0]['value']='13.00'; wb.write_json(path,c)
    else: path.write_text('changed',encoding='utf-8')
    assert 'TRANSLATION_STALE' in codes(workspace)


def test_result_source_change_detected(workspace):
    base=setup_project(workspace); make_bilingual(base)
    (base/'results/computed.csv').write_text('different',encoding='utf-8')
    assert 'RESULT_STALE' in codes(workspace)


def test_duplicate_result_id_detected(workspace):
    base=setup_project(workspace); make_bilingual(base)
    p=base/'results/claims.json'; c=wb.read_json(p); c['results'].append(c['results'][0]); wb.write_json(p,c)
    assert 'RESULT_ID' in codes(workspace)


@pytest.mark.parametrize('value',['NaN','Infinity','12,30',True])
def test_invalid_numeric_claims(workspace,value):
    base=setup_project(workspace); make_bilingual(base)
    p=base/'results/claims.json'; c=wb.read_json(p); c['results'][0]['value']=value; wb.write_json(p,c)
    assert 'RESULT_VALUE' in codes(workspace)


def test_translation_must_follow_authority(workspace):
    base=setup_project(workspace); make_bilingual(base)
    c=load(base); c['manuscript']['authoritative_source']='paper/zh/other.txt'; save(base,c)
    assert 'TRANSLATION_AUTHORITY' in codes(workspace)


def test_mcm_support_and_ai_separate_file_rejected(workspace):
    base=setup_project(workspace,'mcm-icm',2027)
    (base/'submission/support.zip').write_bytes(b'zip')
    (base/'submission/ai.pdf').write_bytes(b'pdf')
    c=load(base); c['deliverables'].update(support='submission/support.zip',ai_details='submission/ai.pdf'); save(base,c)
    assert {'UNACCEPTED_SUPPORT','AI_PLACEMENT'}.issubset(codes(workspace))


def test_mcm_missing_ai_boundary(workspace):
    base=setup_project(workspace,'mcm-icm',2027)
    (base/'submission/0000000.pdf').write_bytes(b'not inspected as PDF in config-only check')
    c=load(base); c['deliverables'].update(solution='submission/0000000.pdf',control_number='0000000',ai_used='yes'); save(base,c)
    assert 'AI_BOUNDARY' in codes(workspace)


def test_cumcm_requires_ai_details_when_used(workspace):
    base=setup_project(workspace,'cumcm',2026)
    c=load(base); c['deliverables']['ai_used']='yes'; save(base,c)
    assert 'AI_DETAILS' in codes(workspace)


def test_workflow_state_preserved(workspace):
    base=setup_project(workspace)
    p=base/'workflow_control/state.json'; before=p.read_bytes()
    wb.check_project(workspace,'sample')
    assert p.read_bytes()==before


def test_unfounded_receipt_detected(workspace):
    base=setup_project(workspace)
    c=load(base); c['submission']['status']='SUBMISSION_CONFIRMED'; save(base,c)
    assert 'SUBMISSION_RECEIPT' in codes(workspace)


def test_profile_status_not_inherited(workspace):
    base=setup_project(workspace,'mcm-icm',2027)
    assert wb.profile(workspace,'mcm-icm',2027)['source_status']=='OFFICIAL_PAGES_READ'
    assert load(base)['rules']['status']=='NOT_VERIFIED'


def test_unregistered_project_found(workspace):
    wb.write_json(workspace/'projects/other/workflow_control/state.json',{})
    assert wb.discover(workspace)['unregistered_roots']==['projects/other']


def test_old_state_year_does_not_migrate(workspace):
    base=setup_project(workspace,'mcm-icm',2027)
    p=base/'workflow_control/state.json'; c=wb.read_json(p); c['contest']['year']=2026; wb.write_json(p,c)
    assert 'STATE_YEAR' in codes(workspace)


def test_old_state_problem_does_not_migrate(workspace):
    base=setup_project(workspace,'cumcm',2026)
    c=load(base); c['contest']['problem']='B'; save(base,c)
    p=base/'workflow_control/state.json'; c=wb.read_json(p); c['contest']['problem']='C题'; wb.write_json(p,c)
    assert 'STATE_PROBLEM' in codes(workspace)


def test_equivalent_problem_spelling_is_compatible(workspace):
    base=setup_project(workspace,'cumcm',2026)
    c=load(base); c['contest']['problem']='C'; save(base,c)
    p=base/'workflow_control/state.json'; c=wb.read_json(p); c['contest']['problem']='C题'; wb.write_json(p,c)
    assert 'STATE_PROBLEM' not in codes(workspace)


def test_registered_scalar_matches_json_source(workspace):
    base=setup_project(workspace)
    source=base/'results/source.json'; wb.write_json(source,{'nested':{'cost':12.3}})
    wb.write_json(base/'results/claims.json',{'results':[{'id':'cost','value':'12.4','unit':'CNY',
        'scope':'toy','source':'results/source.json','source_key':['nested','cost'],
        'source_sha256':wb.digest(source),'verification':'PROVIDED'}]})
    assert 'RESULT_VALUE_MISMATCH' in codes(workspace)


def test_incompatible_saved_verification_detected(workspace):
    base=setup_project(workspace)
    wb.write_json(base/'results/summary.json',{'cost':35126.95})
    wb.write_json(base/'results/check.json',{'cost':35126.85})
    c=load(base); c['consistency_checks']=[{'id':'cost-check','left':{'path':'results/summary.json','key':['cost']},
        'right':{'path':'results/check.json','key':['cost']},'absolute_tolerance':'0.00001'}]; save(base,c)
    assert 'CROSS_RESULT_MISMATCH' in codes(workspace)


@pytest.mark.parametrize('name,content',[('broken.png',b'0'),('broken.svg',b'0')])
def test_one_byte_figure_not_accepted(workspace,name,content):
    base=setup_project(workspace)
    (base/'figures'/name).write_bytes(content)
    c=load(base); c['asset_integrity']=[f'figures/{name}']; save(base,c)
    assert 'ASSET_INVALID' in codes(workspace)


def test_missing_historical_input_not_treated_as_reproduced(workspace):
    base=setup_project(workspace)
    wb.write_json(base/'references/old-run.json',{'input_files':[{'path':str(base/'inputs/absent.xlsx'),'sha256':'a'}]})
    c=load(base); c['legacy_input_manifest']='references/old-run.json'; save(base,c)
    assert 'LEGACY_INPUT_MISSING' in codes(workspace)


def test_non_numeric_source_field_becomes_finding(workspace):
    base=setup_project(workspace)
    source=base/'results/source.json'; wb.write_json(source,{'cost':'not-numeric'})
    wb.write_json(base/'results/claims.json',{'results':[{'id':'cost','value':'12','unit':'CNY',
        'scope':'toy','source':'results/source.json','source_key':['cost'],
        'source_sha256':wb.digest(source),'verification':'PROVIDED'}]})
    assert 'RESULT_CONTRACT' in codes(workspace)


def test_register_result_preserves_source_and_marks_provided(workspace):
    base=setup_project(workspace)
    p=base/'results/output.json'; wb.write_json(p,{'cost':12.3}); before=p.read_bytes()
    wb.register_result(workspace,'sample','cost','results/output.json',['cost'],'CNY','toy')
    record=wb.read_json(base/'results/claims.json')['results'][0]
    assert record['verification']=='PROVIDED' and record['value']=='12.3'
    assert p.read_bytes()==before and record['source_sha256']==wb.digest(p)


def test_register_duplicate_requires_explicit_replace(workspace):
    base=setup_project(workspace)
    p=base/'results/output.json'; wb.write_json(p,{'cost':12.3})
    wb.register_result(workspace,'sample','cost','results/output.json',['cost'],'CNY','toy')
    before=(base/'results/claims.json').read_bytes()
    with pytest.raises(ValueError): wb.register_result(workspace,'sample','cost','results/output.json',['cost'],'CNY','toy')
    assert (base/'results/claims.json').read_bytes()==before


def test_result_contract_cannot_source_itself(workspace):
    base=setup_project(workspace)
    before=(base/'results/claims.json').read_bytes()
    with pytest.raises(ValueError): wb.register_result(workspace,'sample','cost','results/claims.json',['cost'],'CNY','toy')
    assert (base/'results/claims.json').read_bytes()==before


def test_binding_registers_only_versions_not_human_review(workspace):
    base=setup_project(workspace); make_bilingual(base)
    wb.write_json(base/'paper/translations.json',{'artifacts':[]})
    before=(base/'paper/en/main.txt').read_bytes()
    wb.bind_translation(workspace,'sample','paper/en/main.txt','en',['q1.cost'])
    record=wb.read_json(base/'paper/translations.json')['artifacts'][0]
    assert record['review_status']=='HUMAN_REVIEW_PENDING'
    assert (base/'paper/en/main.txt').read_bytes()==before


def test_binding_refresh_resets_old_review(workspace):
    base=setup_project(workspace); make_bilingual(base)
    p=base/'paper/translations.json'; data=wb.read_json(p)
    data['artifacts'][0]['review_status']='HUMAN_REVIEWED'; wb.write_json(p,data)
    with pytest.raises(ValueError): wb.bind_translation(workspace,'sample','paper/en/main.txt','en',['q1.cost'])
    wb.bind_translation(workspace,'sample','paper/en/main.txt','en',['q1.cost'],refresh=True)
    assert wb.read_json(p)['artifacts'][0]['review_status']=='HUMAN_REVIEW_PENDING'


def test_binding_unknown_result_rejected(workspace):
    base=setup_project(workspace); make_bilingual(base)
    with pytest.raises(ValueError): wb.bind_translation(workspace,'sample','paper/en/main.txt','en',['unknown'],refresh=True)


def test_binding_same_language_rejected(workspace):
    base=setup_project(workspace); make_bilingual(base)
    with pytest.raises(ValueError): wb.bind_translation(workspace,'sample','paper/en/main.txt','zh',['q1.cost'],refresh=True)


def test_binding_manifest_cannot_overwrite_manuscript(workspace):
    base=setup_project(workspace); make_bilingual(base)
    c=load(base); c['paths']['translations']='paper/en/main.txt'; save(base,c)
    before=(base/'paper/en/main.txt').read_bytes()
    with pytest.raises(ValueError): wb.bind_translation(workspace,'sample','paper/en/main.txt','en',['q1.cost'])
    assert (base/'paper/en/main.txt').read_bytes()==before


@pytest.mark.parametrize('status',['FAIL','STALE'])
def test_failed_or_stale_result_is_error_not_pending(workspace,status):
    base=setup_project(workspace); make_bilingual(base)
    p=base/'results/claims.json'; c=wb.read_json(p); c['results'][0]['verification']=status; wb.write_json(p,c)
    report=wb.check_project(workspace,'sample')
    findings=[i for i in report['issues'] if i['code']=='RESULT_VERIFICATION']
    assert findings and all(i['level']=='ERROR' for i in findings)
    assert report['config_status']=='FAIL'


def test_result_registration_refuses_project_config_overwrite(workspace):
    base=setup_project(workspace)
    wb.write_json(base/'results/output.json',{'cost':12})
    c=load(base); c['paths']['result_contract']='project.json'; save(base,c)
    before=(base/'project.json').read_bytes()
    with pytest.raises(ValueError): wb.register_result(workspace,'sample','cost','results/output.json',['cost'],'CNY','toy')
    assert (base/'project.json').read_bytes()==before


def test_doctor_reports_the_interpreter_that_was_probed():
    report = wb.doctor()
    assert report['executable_path'] == wb.sys.executable
    assert report['python'] == wb.sys.version.split()[0]


def test_doctor_reports_importable_modules_only(tmp_path, monkeypatch):
    """A module that exists but raises on import must not be reported available."""
    (tmp_path/'half_installed.py').write_text('import absent_package_zzz\n', encoding='utf-8')
    monkeypatch.syspath_prepend(str(tmp_path))
    assert wb.importlib.util.find_spec('half_installed') is not None
    probe = wb.probe_module('half_installed')
    assert probe['status'] == 'BROKEN'
    assert 'absent_package_zzz' in probe['detail']


def test_doctor_separates_missing_from_broken(tmp_path, monkeypatch):
    (tmp_path/'broken_probe.py').write_text('raise RuntimeError("probe failure")\n', encoding='utf-8')
    monkeypatch.syspath_prepend(str(tmp_path))
    assert wb.probe_module('broken_probe')['status'] == 'BROKEN'
    assert wb.probe_module('absent_package_zzz')['status'] == 'MISSING'
    assert wb.probe_module('json')['status'] == 'OK'


def test_doctor_module_map_matches_module_details():
    report = wb.doctor()
    assert set(report['modules']) == set(wb.DOCTOR_MODULES)
    for name, available in report['modules'].items():
        assert available == (report['module_details'][name]['status'] == 'OK')
    assert report['blocking']['modules_broken'] == [
        n for n, i in report['module_details'].items() if i['status'] == 'BROKEN']
    assert set(report['blocking']['executables_missing']).isdisjoint(
        [n for n, p in report['executables'].items() if p])


def report_with(broken=(), missing=(), executables=()):
    return {'blocking': {'modules_broken': list(broken), 'modules_missing': list(missing),
                         'executables_missing': list(executables)}}


def test_doctor_exit_code_fails_only_on_broken_modules():
    """Missing optional pieces are informational; a broken import is a defect."""
    assert wb.doctor_exit_code(report_with()) == 0
    assert wb.doctor_exit_code(report_with(missing=['numpy'])) == 0
    assert wb.doctor_exit_code(report_with(executables=['xelatex'])) == 0
    assert wb.doctor_exit_code(report_with(broken=['scipy'], missing=['numpy'])) == 1


def test_doctor_strict_exit_code_fails_on_any_missing_piece():
    assert wb.doctor_exit_code(report_with(), strict=True) == 0
    assert wb.doctor_exit_code(report_with(missing=['numpy']), strict=True) == 1
    assert wb.doctor_exit_code(report_with(executables=['xelatex']), strict=True) == 1


def test_doctor_command_exit_code_follows_the_report(monkeypatch, capsys):
    monkeypatch.setattr(wb.sys, 'argv', ['manage.py', 'doctor'])
    monkeypatch.setattr(wb, 'probe_module', lambda name: {'status': 'OK', 'detail': None})
    monkeypatch.setattr(wb.shutil, 'which', lambda name: 'found')
    assert wb.main() == 0
    assert json.loads(capsys.readouterr().out)['blocking']['modules_broken'] == []
    monkeypatch.setattr(wb, 'probe_module',
                        lambda name: {'status': 'BROKEN' if name == 'scipy' else 'OK', 'detail': 'probe failure'})
    assert wb.main() == 1
    assert json.loads(capsys.readouterr().out)['blocking']['modules_broken'] == ['scipy']


def test_doctor_strict_flag_is_wired_to_the_exit_code(monkeypatch):
    monkeypatch.setattr(wb.sys, 'argv', ['manage.py', 'doctor', '--strict'])
    monkeypatch.setattr(wb, 'probe_module', lambda name: {'status': 'OK', 'detail': None})
    monkeypatch.setattr(wb.shutil, 'which', lambda name: None)
    assert wb.main() == 1


@pytest.mark.parametrize('name', ['con', 'nul', 'com1', 'lpt9', 'aux', 'prn'])
def test_windows_reserved_name_does_not_create_project(workspace, name):
    with pytest.raises(ValueError, match='Windows'):
        wb.init_project(workspace, name, 'practice', 2027)
    assert not (workspace/'projects').exists()


def test_failed_replace_preserves_previous_registry(workspace, monkeypatch):
    path = workspace/'workbench/registry.json'
    wb.write_json(path, {'projects': []})
    old = path.read_bytes()

    def fail(*args):
        raise PermissionError('locked by another program')

    monkeypatch.setattr(wb.os, 'replace', fail)
    with pytest.raises(PermissionError):
        wb.write_json(path, {'projects': ['new']})
    assert path.read_bytes() == old
    assert not list(path.parent.glob('.workbench-*.tmp'))


def test_precise_registered_result_and_list_index(workspace):
    base = setup_project(workspace)
    source = base/'results/calc.json'
    source.write_text('{"scores":[0.1234567890123456789012]}')
    args = workspace, 'sample', 'mae', 'results/calc.json', ['scores', '0'], 'kg', 'test'
    assert wb.register_result(*args)['value'] == '0.1234567890123456789012'
    assert 'RESULT_VALUE_MISMATCH' not in codes(workspace)
    source.write_text('{"scores":[5],"scores":[6]}')
    with pytest.raises(ValueError, match='Duplicate'):
        wb.register_result(*args, replace=True)


def test_missing_receipt_cannot_be_reported_as_confirmed(workspace):
    base = setup_project(workspace)
    conf = load(base)
    conf['submission'].update(status='SUBMISSION_CONFIRMED', receipt='submission/missing.pdf')
    save(base, conf)
    assert wb.check_project(workspace, 'sample')['submission_status'] == 'NOT_VERIFIED'
    assert 'SUBMISSION_RECEIPT' in codes(workspace)


def test_check_reconciles_checkpoint_without_rewriting_state(workspace):
    base = setup_project(workspace)
    state = base/'workflow_control/state.json'
    snapshot = base/'results/snapshot.json'
    wb.write_json(snapshot, {'loss': 31})
    record = wb.read_json(state)
    record['checkpoint'] = {'path': 'results/snapshot.json', 'hash': wb.digest(snapshot)}
    wb.write_json(state, record)
    before = state.read_bytes()
    report = wb.check_project(workspace, 'sample')['workflow']
    assert report['checkpoint'] == 'VERSION_MATCH' and report['phase'] == 'PREPARATION'
    assert report['recorded_gates'] == {'G0': 'PENDING'}
    wb.write_json(snapshot, {'loss': 32})
    report = wb.check_project(workspace, 'sample')['workflow']
    assert report['checkpoint'] == 'STALE'
    assert report['repair_before_resuming'][0]['code'] == 'CHECKPOINT_STALE'
    assert state.read_bytes() == before


def test_corrupt_state_reported_as_project_error(workspace):
    base = setup_project(workspace)
    (base/'workflow_control/state.json').write_text('{')
    assert 'WORKFLOW_STATE' in codes(workspace)
