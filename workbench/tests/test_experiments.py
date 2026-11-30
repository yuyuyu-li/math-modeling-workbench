"""Exercise scientific comparison failures and contest/language routing with synthetic outputs."""
from importlib.util import spec_from_file_location,module_from_spec
from pathlib import Path
import hashlib,json,shutil,subprocess,sys
import pytest

BASE=Path(__file__).resolve().parents[2]
def module(name,file):
    spec=spec_from_file_location(name,file);m=module_from_spec(spec);spec.loader.exec_module(m);return m
ex=module('experiment_checker_under_test',BASE/'workbench/experiments.py')
wb=module('workbench_for_experiment_tests',BASE/'workbench/manage.py')

@pytest.fixture
def case(tmp_path):
    shutil.copytree(BASE/'workbench/profiles',tmp_path/'workbench/profiles')
    wb.init_project(tmp_path,'sample','practice',2026)
    root=tmp_path/'projects/sample'
    (root/'src/evaluate.py').write_text('# Synthetic evaluator identity fixture; never executed.\n',encoding='utf-8')
    (root/'inputs/raw/data.csv').write_text('id,x\nfixture-a,1\nfixture-b,2\n',encoding='utf-8')
    def ref(path):return {'path':path,'sha256':wb.digest(root/path)}
    contract={'schema_version':1,'metric':{'name':'route_length','unit':'km','direction':'min'},
        'evaluation_mode':'holdout','selection_split':'validation','repetitions':1,
        'evaluator':ref('src/evaluate.py'),'inputs':[ref('inputs/raw/data.csv')],
        'constraints':[{'id':'missed_orders','unit':'orders','operator':'eq','limit':0}],
        'baseline':{'id':'baseline','outputs':[]},'trials':[]}
    def run(ident,values,seeds=None,missed=0,status='completed'):
        outputs=[]
        for k,value in enumerate(values):
            row={'status':status,'split':contract['selection_split'],'seed':(seeds or list(range(len(values))))[k],
                'metric':dict(contract['metric'],value=value),
                'constraints':{'missed_orders':{'value':missed,'unit':'orders'}},
                'provenance':{'evaluator_sha256':contract['evaluator']['sha256'],
                  'inputs':{r['path']:r['sha256'] for r in contract['inputs']}}}
            path=f'results/{ident}-{k}.json';wb.write_json(root/path,row);outputs.append(ref(path))
        group={'id':ident,'hypothesis':'Synthetic fixture hypothesis','outputs':outputs}
        if ident=='baseline':contract['baseline']=group
        else:contract['trials'].append(group)
        return group
    def save():wb.write_json(root/'workflow_control/experiments.json',contract)
    def check(language='zh'):
        save();return ex.check_experiments(root,'workflow_control/experiments.json',language)
    return tmp_path,root,contract,run,save,check,ref

def edit_output(case,group,change):
    _,root,_,_,_,_,ref=case
    path=group['outputs'][0]['path'];data=wb.read_json(root/path);change(data)
    wb.write_json(root/path,data);group['outputs'][0]=ref(path)

def test_constraints_override_lower_distance_and_checker_is_read_only(case):
    _,root,c,run,save,check,_=case
    run('baseline',[1200]);run('short-but-missing',[900],missed=2);run('feasible',[1000]);save()
    before={p.relative_to(root).as_posix():wb.digest(p) for p in root.rglob('*') if p.is_file()}
    report=check()
    assert [g['decision'] for g in report['groups']]==['BASELINE','REJECT_CONSTRAINT','RETAIN']
    assert report['retained_group']=='feasible' and report['retained_mean']=='1000'
    assert report['verification']=='PROVIDED_OUTPUTS_ONLY'
    after={p.relative_to(root).as_posix():wb.digest(p) for p in root.rglob('*') if p.is_file()}
    assert before==after

def test_repeated_mean_not_best_seed_decides(case):
    _,_,c,run,_,check,_=case;c['repetitions']=2
    run('baseline',[10,10],[17,23]);run('lucky-one',[1,25],[17,23])
    report=check('en')
    assert report['groups'][1]['mean']=='13'
    assert report['groups'][1]['decision']=='REJECT_NO_IMPROVEMENT'
    assert report['retained_group']=='baseline'

@pytest.mark.parametrize('seeds',[[17,17],[17,24]])
def test_duplicate_or_unpaired_seeds_are_not_ranked(case,seeds):
    _,_,c,run,_,check,_=case;c['repetitions']=2
    run('baseline',[10,10],[17,23]);run('trial',[3,4],seeds)
    r=check();assert r['status']=='FAIL' and r['retained_group']=='baseline'
    assert r['groups'][1]['decision']=='NOT_COMPARABLE'

@pytest.mark.parametrize('target',['metric','constraint','provenance','split'])
def test_incompatible_outputs_do_not_win(case,target):
    _,_,_,run,_,check,_=case;run('baseline',[10]);g=run('trial',[1])
    def change(row):
        if target=='metric':row['metric']['unit']='m'
        elif target=='constraint':row['constraints']['missed_orders']['unit']='percent'
        elif target=='provenance':row['provenance']['evaluator_sha256']='0'*64
        else:row['split']='test'
    edit_output(case,g,change);r=check()
    assert r['status']=='FAIL' and r['retained_group']=='baseline'

@pytest.mark.parametrize('file',['src/evaluate.py','inputs/raw/data.csv','results/trial-0.json'])
def test_stale_versions_cannot_inherit_comparison(case,file):
    _,root,_,run,_,check,_=case;run('baseline',[10]);run('trial',[1])
    with (root/file).open('a',encoding='utf-8') as f:f.write('\n')
    if file.startswith('results'):
        r=check();assert r['status']=='FAIL' and r['retained_group']=='baseline'
    else:
        with pytest.raises(ValueError,match='STALE'):check()

@pytest.mark.parametrize('value',[True,'NaN','Infinity',{},None])
def test_invalid_scalar_cannot_be_a_better_result(case,value):
    _,_,_,run,_,check,_=case;run('baseline',[10]);run('trial',[value])
    r=check();assert r['status']=='FAIL' and r['retained_group']=='baseline'

def test_zero_maximum_negative_values_and_threshold(case):
    _,_,c,run,_,check,_=case;c['metric']['direction']='max';c['minimum_improvement']='0.5'
    run('baseline',[-1]);run('zero',[0]);run('too-small',['0.2']);run('enough',['0.5'])
    r=check();assert [g['decision'] for g in r['groups']]==['BASELINE','RETAIN','REJECT_NO_IMPROVEMENT','RETAIN']
    assert r['retained_mean']=='0.5'

@pytest.mark.parametrize('status',['failed','timeout'])
def test_recorded_failures_are_preserved_without_numeric_promotion(case,status):
    _,_,_,run,_,check,_=case;run('baseline',[10]);run('bad',[None],status=status)
    r=check();assert r['status']=='CHECKS_PASS' and r['groups'][1]['decision']=='FAILED'
    assert r['groups'][1]['failed_runs'][0]['status']==status and r['retained_group']=='baseline'

def test_final_test_not_used_for_selection(case):
    _,_,c,run,_,check,_=case;c['selection_split']='test';run('baseline',[10])
    with pytest.raises(ValueError,match='final test'):check()

def test_invalid_baseline_prevents_all_rankings(case):
    _,_,_,run,_,check,_=case;run('baseline',[10],missed=1);run('trial',[1])
    r=check();assert r['status']=='FAIL' and r['retained_group'] is None
    assert all(g['decision']=='NOT_COMPARABLE' for g in r['groups'])

def test_output_reuse_cannot_fake_repetitions(case):
    _,_,c,run,_,check,_=case;run('baseline',[10]);g=run('trial',[1]);g['outputs']=c['baseline']['outputs']
    r=check();assert r['status']=='FAIL' and r['groups'][1]['decision']=='NOT_COMPARABLE'

def test_path_escape_is_refused_and_external_file_untouched(case):
    workspace,_,c,run,_,check,_=case;run('baseline',[10])
    outside=workspace/'do-not-touch.txt';outside.write_text('user edit',encoding='utf-8')
    c['evaluator']={'path':'../../do-not-touch.txt','sha256':wb.digest(outside)}
    with pytest.raises(ValueError,match='inside'):check()
    assert outside.read_text(encoding='utf-8')=='user edit'

@pytest.mark.parametrize('contest,year,work,submit,report_language',[
 ('cumcm',2026,'zh','zh','zh'),('cumcm',2026,'en','zh','en'),
 ('mcm-icm',2027,'zh','en','zh'),('mcm-icm',2027,'en','en','en')])
def test_cli_contest_language_matrix_from_nested_directory(case,contest,year,work,submit,report_language):
    workspace,root,c,run,save,_,_=case
    conf=wb.new_config('sample',contest,year,work,submit,'prepare');wb.write_json(root/'project.json',conf)
    run('baseline',[10]);run('trial',[9]);save()
    command=[sys.executable,'-X','utf8',str(BASE/'workbench/manage.py'),'--workspace',str(workspace),
             'experiment-check','sample','--contract','workflow_control/experiments.json']
    done=subprocess.run(command,cwd=root/'paper',capture_output=True,text=True,encoding='utf-8')
    assert done.returncode==0,done.stderr
    r=json.loads(done.stdout)
    assert r['report_language']==report_language and r['project']['languages']['submission']==submit
    assert r['retained_group']=='trial' and r['verification']=='PROVIDED_OUTPUTS_ONLY'
    assert wb.read_json(root/'project.json')==conf

def test_report_language_override_does_not_change_decision(case):
    _,_,_,run,_,check,_=case;run('baseline',[10]);run('trial',[9])
    zh=check('zh');en=check('en')
    assert zh['retained_group']==en['retained_group']=='trial'
    assert zh['groups'][1]['message']!=en['groups'][1]['message']

def test_fixed_benchmark_for_optimization_without_artificial_train_split(case):
    _,_,c,run,_,check,_=case;c['evaluation_mode']='fixed_benchmark';c['selection_split']='benchmark'
    run('baseline',[10]);run('trial',[9]);r=check()
    assert r['retained_group']=='trial' and r['evaluation_mode']=='fixed_benchmark'

def test_signed_cancellation_does_not_turn_worse_candidate_into_improvement(case):
    _,_,c,run,_,check,_=case;c['repetitions']=3
    run('baseline',['1e30','-1','-1e30']);run('worse',['-0.1']*3)
    r=check()
    assert r['retained_group']=='baseline' and r['groups'][1]['decision']=='REJECT_NO_IMPROVEMENT'
    assert r['groups'][0]['mean_exact']=={'numerator':'-1','denominator':'3'}
    assert r['groups'][1]['mean_exact']=={'numerator':'-1','denominator':'10'}

def test_decision_does_not_reparse_rounded_display_for_repeating_fraction(case):
    _,_,c,run,_,check,_=case;c['repetitions']=3;c['metric']['direction']='max'
    run('baseline',['0.3333333333333333333333333333']*3)
    run('slightly-higher',[1,0,0])
    r=check()
    assert r['retained_group']=='slightly-higher' and r['decision_arithmetic']=='EXACT_RATIONAL'
    assert r['groups'][1]['mean_exact']=={'numerator':'1','denominator':'3'}
    assert r['groups'][1]['improvement_exact']['numerator']=='1'

def test_changed_output_between_version_check_and_parse_is_not_promoted(case,monkeypatch):
    _,root,_,run,_,check,_=case;run('baseline',[10]);run('trial',[20])
    original=ex.checked_reference
    def concurrent_edit(base,ref):
        result=original(base,ref)
        if ref['path']=='results/trial-0.json':
            row=wb.read_json(root/ref['path']);row['metric']['value']=1
            wb.write_json(root/ref['path'],row)
        return result
    monkeypatch.setattr(ex,'checked_reference',concurrent_edit)
    r=check()
    assert r['status']=='FAIL' and r['retained_group']!='trial'
    assert wb.read_json(root/'results/trial-0.json')['metric']['value']==1

def test_input_changed_after_hash_check_invalidates_comparison_without_rollback(case,monkeypatch):
    _,root,_,run,_,check,_=case;run('baseline',[10]);run('trial',[9])
    original=ex.checked_reference
    def concurrent_edit(base,ref):
        result=original(base,ref)
        if ref['path']=='inputs/raw/data.csv':(root/ref['path']).write_text('user concurrent edit\n',encoding='utf-8')
        return result
    monkeypatch.setattr(ex,'checked_reference',concurrent_edit)
    r=check()
    assert r['status']=='FAIL' and r['retained_group'] is None
    assert (root/'inputs/raw/data.csv').read_text(encoding='utf-8')=='user concurrent edit\n'

def test_same_path_input_cannot_replace_earlier_evaluator_version_binding(case,monkeypatch):
    _,root,c,run,_,check,_=case
    new_content=b'# User changed evaluator while the checker reads references.\n'
    new_sha=hashlib.sha256(new_content).hexdigest()
    c['inputs']=[{'path':'src/evaluate.py','sha256':new_sha}]
    run('baseline',[10]);run('trial',[9])
    original=ex.checked_reference
    def concurrent_edit(base,ref):
        result=original(base,ref)
        if ref==c['evaluator']:(root/'src/evaluate.py').write_bytes(new_content)
        return result
    monkeypatch.setattr(ex,'checked_reference',concurrent_edit)
    with pytest.raises(ValueError,match='Conflicting source versions'):check()
    assert (root/'src/evaluate.py').read_bytes()==new_content

def test_later_same_path_output_version_cannot_hide_changed_retained_baseline(case,monkeypatch):
    _,root,c,run,_,check,_=case
    baseline=run('baseline',[10]);candidate=run('trial',[9])
    payload=(root/candidate['outputs'][0]['path']).read_bytes()
    candidate['outputs']=[{'path':baseline['outputs'][0]['path'],'sha256':hashlib.sha256(payload).hexdigest()}]
    original=ex.checked_reference
    def concurrent_edit(base,ref):
        if ref==candidate['outputs'][0]:(root/ref['path']).write_bytes(payload)
        return original(base,ref)
    monkeypatch.setattr(ex,'checked_reference',concurrent_edit)
    r=check()
    assert r['status']=='FAIL' and r['retained_group'] is None
    assert baseline['outputs'][0]['path'] in r['changed_during_check']
    assert (root/baseline['outputs'][0]['path']).read_bytes()==payload
