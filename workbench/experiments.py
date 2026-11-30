"""Read-only comparison of version-bound experiment outputs. Never runs user code."""
from decimal import Decimal, InvalidOperation, DecimalException, localcontext
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import re

SCOPE={
    'zh':'仅核对已提供输出、版本和比较约定；未运行评估器，不认证数学正确性、无泄漏、译文或获奖。',
    'en':'Checks provided outputs, versions and comparison contracts only. Does not run the evaluator or certify mathematics, absence of leakage, translation or awards.'}
MESSAGES={
    'RETAIN':('约束通过且达到改进阈值，作为当前候选保留。','Feasible and meets the improvement threshold; retain as the current candidate.'),
    'REJECT_CONSTRAINT':('违反已声明约束，拒绝作为改进。','Violates a declared constraint; reject as an improvement.'),
    'REJECT_NO_IMPROVEMENT':('未达到当前基线的改进要求。','Does not meet the improvement requirement against the retained result.'),
    'FAILED':('运行记录为失败或超时，保留记录，不参与指标比较。','Recorded failure or timeout; preserve the record and exclude from comparison.'),
    'NOT_COMPARABLE':('输出不符合比较约定，不能排序。','Output does not satisfy the comparison contract and cannot be ranked.')}

def number(value):
    if isinstance(value,bool) or not isinstance(value,(int,float,str,Decimal)):
        raise ValueError('Expected a finite number, not a boolean/object.')
    try:value=Decimal(str(value))
    except InvalidOperation as exc:raise ValueError('Invalid numeric value.') from exc
    if not value.is_finite():raise ValueError('Nonfinite numeric value.')
    return value

def load(path):
    return parse_json(path.read_bytes())

def parse_json(data):
    def invalid(value):raise ValueError('Nonfinite JSON constant: '+value)
    return json.loads(data.decode('utf-8-sig'),parse_float=Decimal,parse_constant=invalid)

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for part in iter(lambda:stream.read(1024*1024),b''):h.update(part)
    return h.hexdigest()

def inside(root,relative):
    if not isinstance(relative,str) or not relative:raise ValueError('Missing project-relative path.')
    value=Path(relative)
    if value.is_absolute() or '..' in value.parts:raise ValueError('Path must stay inside the project.')
    path=(root/value).resolve()
    if not path.is_relative_to(root):raise ValueError('Path escapes the project.')
    return path

def checked_reference(root,ref):
    if not isinstance(ref,dict):raise ValueError('Expected a version-bound file reference.')
    path=inside(root,ref.get('path'))
    sha=ref.get('sha256','')
    if not isinstance(sha,str) or not re.fullmatch('[0-9a-fA-F]{64}',sha):
        raise ValueError('Expected an actual SHA-256 digest.')
    if not path.is_file():raise ValueError('Missing source: '+ref['path'])
    if digest(path)!=sha.lower():raise ValueError('STALE source: '+ref['path'])
    return path,sha.lower()

def text(value,field):
    if not isinstance(value,str) or not value.strip():raise ValueError('Missing '+field)
    return value

def ratio(value):
    return {'numerator':str(value.numerator),'denominator':str(value.denominator)}

def display(value):
    # Rounded text is for display only. All decisions use the exact Fraction.
    with localcontext() as context:
        context.prec=28
        return str(Decimal(value.numerator)/Decimal(value.denominator))

def check_experiments(project_root,relative,language='zh'):
    """Return an audit, keeping malformed evidence separate from infeasible trials."""
    root=Path(project_root).resolve()
    if language not in SCOPE:raise ValueError('Unsupported report language.')
    contract_path=inside(root,relative)
    contract_bytes=contract_path.read_bytes()
    contract_sha=hashlib.sha256(contract_bytes).hexdigest()
    contract=parse_json(contract_bytes)
    watched={contract_path:contract_sha};binding_conflicts=set()
    def track_reference(ref):
        path,sha=checked_reference(root,ref)
        if path in watched and watched[path]!=sha:
            binding_conflicts.add(path)
            raise ValueError('Conflicting source versions for the same path: '+ref['path'])
        watched[path]=sha
        return path,sha
    if not isinstance(contract,dict):raise ValueError('Experiment contract must be an object.')
    if contract.get('schema_version')!=1:raise ValueError('Unsupported experiment schema.')
    metric=contract['metric']
    name=text(metric['name'],'metric name');unit=text(metric['unit'],'metric unit')
    direction=metric['direction']
    if direction not in ('min','max'):raise ValueError('Metric direction must be min or max.')
    threshold=number(contract.get('minimum_improvement',0))
    if threshold<0:raise ValueError('Negative improvement threshold.')
    mode=contract['evaluation_mode'];split=contract['selection_split']
    if (mode,split) not in [('holdout','validation'),('fixed_benchmark','benchmark')]:
        raise ValueError('Selection requires validation or a fixed benchmark; final test cannot select trials.')
    repeats=contract['repetitions']
    if isinstance(repeats,bool) or not isinstance(repeats,int) or repeats<1:
        raise ValueError('Repetitions must be a positive integer.')
    _,evaluator_sha=track_reference(contract['evaluator'])
    inputs={};resolved_inputs=set()
    if not isinstance(contract['inputs'],list) or not contract['inputs']:raise ValueError('No frozen inputs.')
    for ref in contract['inputs']:
        path,sha=track_reference(ref)
        if path in resolved_inputs:raise ValueError('Duplicate input file.')
        resolved_inputs.add(path);inputs[ref['path']]=sha
    guards=contract.get('constraints',[])
    if not isinstance(guards,list):raise ValueError('Constraints must be a list.')
    guard_ids=set()
    for guard in guards:
        ident=text(guard['id'],'constraint ID')
        if ident in guard_ids:raise ValueError('Duplicate constraint ID.')
        guard_ids.add(ident)
        text(guard['unit'],'constraint unit')
        if guard['operator'] not in ('eq','le','ge'):raise ValueError('Unsupported constraint operator.')
        number(guard['limit'])
    trials=contract['trials']
    if not isinstance(trials,list):raise ValueError('Trials must be a list.')
    groups=[contract['baseline']]+trials
    if any(not isinstance(g,dict) for g in groups):raise ValueError('Run groups must be objects.')
    for group in trials:text(group.get('hypothesis'),'trial hypothesis')
    group_ids=[text(group['id'],'run group ID') for group in groups]
    if len(set(group_ids))!=len(group_ids):raise ValueError('Duplicate run group ID.')
    # Files cannot be reused to impersonate repeated independent observations.
    used_outputs=set();issues=[];means={}

    def inspect(group):
        refs=group['outputs']
        if not isinstance(refs,list) or len(refs)!=repeats:raise ValueError('Repetition count mismatch.')
        values=[];seeds=set();violations=[];failed=[]
        for ref in refs:
            path,expected=track_reference(ref)
            if path in used_outputs:raise ValueError('Output file reused across runs/repetitions.')
            used_outputs.add(path)
            payload=path.read_bytes()
            if hashlib.sha256(payload).hexdigest()!=expected:
                raise ValueError('STALE output changed between version check and read: '+ref['path'])
            row=parse_json(payload)
            status=row['status']
            if status in ('failed','timeout'):
                failed.append({'path':ref['path'],'status':status});continue
            if status!='completed':raise ValueError('Run status is not completed/failed/timeout.')
            if row['split']!=split:raise ValueError('Selection split mismatch.')
            provenance=row['provenance']
            if provenance['evaluator_sha256']!=evaluator_sha or provenance['inputs']!=inputs:
                raise ValueError('Reported input/evaluator provenance mismatch.')
            observed=row['metric']
            if observed['name']!=name or observed['unit']!=unit:
                raise ValueError('Metric name/unit mismatch; no silent unit conversion.')
            value=number(observed['value']);seed=row['seed']
            if isinstance(seed,bool) or not isinstance(seed,(str,int)):raise ValueError('Invalid seed identifier.')
            key=json.dumps(seed,ensure_ascii=False)
            if key in seeds:raise ValueError('Duplicate seed; repetition identity is ambiguous.')
            seeds.add(key);values.append(value)
            for guard in guards:
                item=row['constraints'][guard['id']]
                if item['unit']!=guard['unit']:raise ValueError('Constraint unit mismatch.')
                actual=number(item['value']);limit=number(guard['limit'])
                passes={'eq':actual==limit,'le':actual<=limit,'ge':actual>=limit}[guard['operator']]
                if not passes:violations.append({'path':ref['path'],'constraint':guard['id'],
                    'actual':str(actual),'operator':guard['operator'],'limit':str(limit),'unit':guard['unit']})
        result={'id':group['id'],'seeds':sorted(seeds),'violations':violations,'failed_runs':failed,
                'observations':len(values),'verification':'PROVIDED_OUTPUTS_ONLY'}
        if failed:result['decision']='FAILED'
        elif violations:result['decision']='REJECT_CONSTRAINT'
        else:
            mean=sum((Fraction(v) for v in values),Fraction(0))/len(values)
            means[group['id']]=mean
            result.update(mean=display(mean),mean_exact=ratio(mean),
                          minimum=str(min(values)),maximum=str(max(values)))
        return result

    baseline=None;best=None;best_value=None;reports=[]
    for index,group in enumerate(groups):
        try:
            result=inspect(group)
            if index==0:
                if 'decision' in result:raise ValueError('Baseline failed or violates a constraint.')
                baseline=result;best=result['id'];best_value=means[result['id']]
                result['decision']='BASELINE'
            elif baseline is None:
                result['decision']='NOT_COMPARABLE'
            elif result.get('decision')=='FAILED':pass
            elif result['seeds']!=baseline['seeds']:
                raise ValueError('Seed set differs from baseline; comparison is not paired.')
            elif result.get('decision')=='REJECT_CONSTRAINT':pass
            else:
                previous=best_value;value=means[result['id']]
                improvement=previous-value if direction=='min' else value-previous
                result.update(compared_to=best,improvement=display(improvement),improvement_exact=ratio(improvement))
                if improvement>0 and improvement>=Fraction(threshold):
                    result['decision']='RETAIN';best=result['id'];best_value=value
                else:result['decision']='REJECT_NO_IMPROVEMENT'
        except (ValueError,KeyError,TypeError,OSError,DecimalException,IndexError) as exc:
            result={'id':group.get('id'),'decision':'NOT_COMPARABLE','verification':'NOT_VERIFIED'}
            issues.append({'code':'EXPERIMENT_EVIDENCE_INVALID','group':group.get('id'),'reason':str(exc)})
        if result['decision'] in MESSAGES:
            result['message']=MESSAGES[result['decision']][0 if language=='zh' else 1]
        reports.append(result)
    changed={path.relative_to(root).as_posix() for path in binding_conflicts}
    for path,expected in watched.items():
        try:matches=digest(path)==expected
        except OSError:matches=False
        if not matches:changed.add(path.relative_to(root).as_posix())
    changed=sorted(changed)
    if changed:
        issues.append({'code':'EXPERIMENT_EVIDENCE_CHANGED_DURING_CHECK','paths':changed})
        best=None;best_value=None
        for report in reports:
            report['snapshot_decision']=report['decision']
            report['decision']='NOT_COMPARABLE';report['verification']='NOT_VERIFIED'
            report['message']=MESSAGES['NOT_COMPARABLE'][0 if language=='zh' else 1]
    return {'schema_version':1,'status':'FAIL' if issues else 'CHECKS_PASS',
            'scope':SCOPE[language],'report_language':language,'verification':'PROVIDED_OUTPUTS_ONLY',
            'metric':{'name':name,'unit':unit,'direction':direction},'selection_split':split,
            'evaluation_mode':mode,'repetitions':repeats,'minimum_improvement':str(threshold),
            'retained_group':best,'retained_mean':display(best_value) if best_value is not None else None,
            'retained_mean_exact':ratio(best_value) if best_value is not None else None,
            'decision_arithmetic':'EXACT_RATIONAL','display_precision_significant_digits':28,
            'contract':{'path':relative,'sha256':contract_sha},'changed_during_check':changed,
            'groups':reports,'issues':issues,
            'limitations':['Self-reported provenance is compared with frozen files; execution is not verified.',
                          'Matching split labels and seeds does not prove absence of data leakage or statistical significance.']}
