"""Run one synthetic exercise, preserving versioned outputs and interrupted stages."""
from copy import deepcopy
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
import os
import platform
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

import manage
import practice_paper as paper
from delivery import inspect_project_pdf
from evidence import check_evidence, freeze_evidence
from experiments import inside, digest
from planning import check_plan
from scenarios import check_scenario

WB = Path(__file__).resolve().parent
DATA = 'inputs/raw/inventory.json'
PLAN = 'workflow_control/plan.json'
EXERCISE = 'inventory-v1'
SOURCES = {name: WB/name for name in (
    'scenarios.py', 'practice_paper.py', 'practice.py', 'planning.py', 'manage.py',
    'evidence.py', 'experiments.py', 'solutions.py', 'delivery.py', 'profiles/mcm-icm-2027.json')}
SOURCES['preflight_pdf.py'] = WB.parent/'skills/mcm-icm-preparation/scripts/preflight_pdf.py'
STAGE_FILES = {'solve': ['output', 'table', 'registry'], 'paper': ['manuscript', 'figure', 'spec'],
               'pdf': ['pdf'], 'verify': ['ledger', 'preflight']}
STEPS = tuple(STAGE_FILES)
TASKS = {
    'best_order': ('order_units', 'We recommend', 'For minimum loss, choose'),
    'best_cost': ('expected_loss_usd', 'Expected loss is', 'Daily loss averages'),
    'savings': ('savings_usd', 'Expected savings are', 'the expected saving is'),
    'service_order': ('order_units', 'stockout risk favor', 'With equal weights, choose'),
    'service_cost': ('expected_loss_usd', 'That policy costs', 'at a daily cost of'),
}


def require_pass(report, label):
    if report['status'] != 'CHECKS_PASS':
        raise ValueError(f"{label}: {report.get('issues', report.get('errors'))}")


def paths(run):
    return dict(output=f'results/{run}/inventory.json', registry=f'results/{run}/claims.json',
                table=f'results/{run}/policies.csv', figure=f'figures/en/{run}/policies.svg',
                manuscript=f'paper/en/{run}/inventory.md', pdf=f'submission/{run}/{paper.CONTROL}.pdf',
                spec=f'workflow_control/{run}/run.json', ledger=f'workflow_control/{run}/evidence-ledger.json',
                preflight=f'workflow_control/{run}/preflight.json')


def metadata():
    env = {'python': platform.python_version(), 'os': platform.system()}
    for name in ('numpy', 'matplotlib', 'pdfplumber'):
        try:
            env[name] = version(name)
        except PackageNotFoundError:
            env[name] = 'MISSING'
    return env


def solve(base):
    require_pass(check_plan(base, PLAN), 'plan-check')
    result = check_scenario(base, DATA)
    service = paper.service_row(result)
    result.update(service_order=service['order'], service_cost=service['expected_cost'])
    return result


def register(result, sha, source):
    return {'schema_version': 1, 'results': [
        dict(id=key, value=str(result[key]), unit='units' if key.endswith('order') else 'USD',
             scope='One synthetic day, fixed discrete demand, cost vs equal-weight service policy',
             source=source, source_key=[key], source_sha256=sha, verification='PROVIDED')
        for key in TASKS]}


def specification(project_id, run, result, files, parameters):
    claims = {}
    for key, (column, summary, conclusion) in TASKS.items():
        order = result['service_order' if key.startswith('service_') else 'best_order']
        claims[key] = dict(places=0 if key.endswith('order') else 2,
                           row=parameters['orders'].index(order)+1, column=column,
                           summary=dict(anchor=summary, page=1), conclusion=dict(anchor=conclusion, page=3))
    return dict(schema_version=1, plan=PLAN, seed=result['seed'], parameters=parameters,
                code=[f'src/{run}/{name}' for name in SOURCES],
                command=f'python workbench/manage.py practice {project_id} --run {run}',
                environment=metadata(), table=files['table'], figure=files['figure'], claims=claims)


def put(base, relative, original):
    """Never overwrite a previous artifact. A partially published stage is retryable."""
    target = inside(base, relative)
    if target != base / relative:
        raise ValueError(f'Unexpected link in exercise path: {relative}')
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if not target.is_file() or digest(original) != digest(target):
            raise ValueError(f'Existing artifact differs: {relative}. Preserve it and use a new run or project.')
        return
    # Stage next to the destination, then publish exclusively on NTFS or Linux.
    with TemporaryDirectory(dir=target.parent) as folder:
        staged = Path(folder)/'ready'
        shutil.copyfile(original, staged)
        os.link(staged, target)


def selected(conf, files):
    view = deepcopy(conf)
    view['lifecycle'] = 'PRACTICE_CHECKED'
    view['paths'].update(result_contract=files['registry'], evidence_ledger=files['ledger'])
    view['manuscript']['authoritative_source'] = files['manuscript']
    view['deliverables'].update(solution=files['pdf'], control_number=paper.CONTROL,
                                ai_used='yes', ai_report_start=4)
    return view


def generate(base, conf, run, step, files, tmp):
    def artifact(key):
        return inside(base, files[key])

    out = {key: tmp / Path(name).name for key, name in files.items()}
    if step == 'solve':
        result = solve(base)
        manage.write_json(out['output'], result)
        manage.write_json(out['registry'], register(result, digest(out['output']), files['output']))
        paper.write_table(out['table'], result)
        for name in SOURCES:
            put(base, f'src/{run}/{name}', SOURCES[name])
    elif step == 'paper':
        result = manage.read_json(artifact('output'))
        data = manage.read_json(base/DATA)
        link = '../../../' + files['figure']
        out['manuscript'].write_bytes(paper.paper(result, data, link).encode('utf-8'))
        paper.save_chart(out['figure'], artifact('table'))
        manage.write_json(out['spec'], specification(conf['id'], run, result, files, data))
    elif step == 'pdf':
        paper.export(artifact('manuscript'), artifact('table'), out['pdf'])
    else:
        result = solve(base)
        if result != manage.read_json(artifact('output')):
            raise ValueError('Recomputation mismatch in ' + files['output'])
        # Recreate the entire table and vector chart, not only five cited cells.
        table = tmp/'recomputed.csv'
        paper.write_table(table, result)
        redrawn = tmp/'redrawn.svg'
        paper.save_chart(redrawn, table)
        if digest(table) != digest(artifact('table')) or digest(redrawn) != digest(artifact('figure')):
            raise ValueError('Table or chart differs from recomputation. Check renderer versions and use a new run.')
        report = inspect_project_pdf(base, conf, [paper.AI_TOOL])
        require_pass(report, 'pdf-check')
        report['path'] = files['pdf']
        manage.write_json(out['preflight'], report)
        if artifact('ledger').exists():
            proof = check_evidence(base, conf, files['ledger'])
        else:
            proof = freeze_evidence(base, conf, files['spec'], files['ledger'])
        require_pass(proof, 'evidence-check')
    for key, path in out.items():
        if path.is_file():
            put(base, files[key], path)


def stage_names(step, files, run):
    names = [files[k] for k in STAGE_FILES[step]]
    if step == 'solve':
        names.extend([DATA, PLAN] + [f'src/{run}/{name}' for name in SOURCES])
    return names


def save_state(state, base, checkpoint, run, completed):
    state.update(exercise=EXERCISE, current_phase=completed[-1], run=run,
                 checkpoint=dict(path=checkpoint.relative_to(base).as_posix(), hash=digest(checkpoint)),
                 completion_status='LIMITED_HANDOFF' if completed[-1] == 'verify' else 'IN_PROGRESS',
                 next_action='Inspect every rendered page.' if completed[-1] == 'verify' else STEPS[len(completed)])
    manage.write_json(base/'workflow_control/state.json', state)


def exercise_project(root, project_id, status):
    if not any(x['id'] == project_id for x in manage.entries(root)['projects']):
        if status:
            raise ValueError('No practice project. Omit --status for a new project.')
        manage.init_project(root, project_id, 'mcm-icm', 2027, 'zh', 'en', 'practice')
        base, conf = manage.find_project(root, project_id)
        conf['exercise'] = EXERCISE
        manage.write_json(base/'project.json', conf)
    base, conf = manage.find_project(root, project_id)
    if base != root/'projects'/project_id or conf.get('exercise') != EXERCISE:
        raise ValueError('Use a new project ID. Practice never adopts existing work or live projects.')
    # Only change pointers in unmodified, generated practice configurations.
    template = manage.new_config(project_id, 'mcm-icm', 2027, 'zh', 'en', 'practice')
    template['exercise'] = EXERCISE
    current = re.fullmatch(r'results/(v[1-9][0-9]{0,5})/claims.json', conf['paths']['result_contract'])
    if current:
        template = selected(template, paths(current.group(1)))
    if conf != template:
        raise ValueError('Practice configuration edited. Preserve it and use a new project ID.')
    return base, conf


def inventory(root, project_id, run='v1', through='verify', status=False):
    if not re.fullmatch(r'v[1-9][0-9]{0,5}', run):
        raise ValueError('Use a version like --run v1 or --run v2')
    base, conf = exercise_project(root, project_id, status)
    files = paths(run)
    state_path = inside(base, 'workflow_control/state.json')
    checkpoint = inside(base, f'workflow_control/{run}/checkpoint.json')
    if (base/'project.json').is_symlink() or state_path != base/'workflow_control/state.json' or (
            checkpoint != base/f'workflow_control/{run}/checkpoint.json'):
        raise ValueError('Unexpected link in practice metadata')
    state = manage.read_json(state_path)
    if state.get('exercise') != EXERCISE and state.get('completion_status') != 'NOT_STARTED':
        raise ValueError('Refusing to change an unrelated workflow state')
    record = (manage.read_json(checkpoint) if checkpoint.exists() else
              dict(exercise=EXERCISE, run=run, completed=[], sha256={}))
    completed = record['completed']
    if record['exercise'] != EXERCISE or record['run'] != run or completed != list(STEPS[:len(completed)]):
        raise ValueError('Invalid exercise checkpoint')
    required = {name for step in completed for name in stage_names(step, files, run)}
    if required != set(record['sha256']):
        raise ValueError('Incomplete exercise checkpoint file set. Preserve it and choose another --run.')
    stale = [key for key, value in record['sha256'].items()
             if not inside(base, key).is_file() or digest(inside(base, key)) != value]
    for name in SOURCES:
        key = f'src/{run}/{name}'
        if completed and record['sha256'].get(key) != digest(SOURCES[name]):
            stale.append(SOURCES[name].relative_to(WB.parent).as_posix())
    if stale:
        return dict(status='FAIL', stale=stale, completed=completed, run=run,
                    next_action='Preserve old artifacts. Restore missing inputs or select a new --run or project.')
    if not status:
        for name in [DATA, PLAN]:
            put(base, name, WB/'examples/scenarios'/Path(name).name)
        view = selected(conf, files)
        if completed and completed[-1] == 'verify':
            require_pass(check_evidence(base, view, files['ledger']), 'evidence-check')
            require_pass(inspect_project_pdf(base, view, [paper.AI_TOOL]), 'pdf-check')
            if state.get('run') == run and state.get('current_phase') != 'verify':
                manage.write_json(base/'project.json', view)
                save_state(state, base, checkpoint, run, completed)
        for step in STEPS[len(completed):STEPS.index(through)+1]:
            with TemporaryDirectory(dir=base) as folder:
                try:
                    generate(base, view, run, step, files, Path(folder))
                except ImportError as exc:
                    raise ValueError(f'{step}: {exc}. Install workbench/requirements-optional.txt and retry.') from exc
            completed.append(step)
            names = stage_names(step, files, run)
            record['sha256'].update({name: digest(inside(base, name)) for name in names})
            record['updated_at'] = datetime.now(timezone.utc).isoformat()
            manage.write_json(checkpoint, record)
            if step == 'verify':
                manage.write_json(base/'project.json', view)
            save_state(state, base, checkpoint, run, completed)
    done = len(completed) == len(STEPS)
    return dict(status='PRACTICE_CHECKED' if done else 'IN_PROGRESS', project=project_id, run=run,
                completed=completed, files={k: v for k, v in files.items() if v in record['sha256']},
                next_action='Inspect every rendered page.' if done else STEPS[len(completed)],
                full_compliance='NOT_VERIFIED', submission='NOT_SUBMITTED')
