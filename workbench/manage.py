"""Local bilingual modeling workbench. Standard-library only; never submits work."""
from __future__ import annotations
import argparse
from decimal import Decimal, InvalidOperation
import hashlib
import importlib.util
import json
import os
import tempfile
from pathlib import Path
import re
import shutil
import sys
import xml.etree.ElementTree as ET

DEFAULT_ROOT = Path(__file__).resolve().parents[1]
LANGS = ('zh', 'en')
EXCLUDED = {'.git', '.agents', '.codex', '__pycache__', '.pytest_cache', 'node_modules', '.venv'}


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Serialize before touching the previous registration. A killed writer can
    # leave a temporary file but never a partially written state.json.
    data = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    f = tempfile.NamedTemporaryFile('w', encoding='utf-8', newline='\n', dir=path.parent,
                                    prefix='.workbench-', suffix='.tmp', delete=False)
    try:
        with f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def json_value(root, ref):
    def unique(pairs):
        result = dict(pairs)
        if len(pairs) != len(result):
            raise ValueError('Duplicate JSON key in computed source')
        return result

    value = json.loads(inside(root, ref['path']).read_text(encoding='utf-8-sig'),
                       parse_float=Decimal, object_pairs_hook=unique)
    for key in ref['key']:
        if isinstance(value, list):
            if not re.fullmatch(r'0|[1-9][0-9]*', str(key)):
                raise ValueError('Use a nonnegative array index in the source key')
            key = int(key)
        value = value[key]
    number = Decimal(str(value))
    if not number.is_finite():
        raise ValueError('Nonfinite comparison value.')
    return number


def inside(root, relative):
    root = Path(root).resolve()
    value = Path(relative)
    if value.is_absolute() or '..' in value.parts:
        raise ValueError(f'Expected a project-relative path: {relative}')
    path = (root / value).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f'Path escapes project: {relative}')
    return path


def profile(root, contest, year):
    name = 'practice' if contest == 'practice' else f'{contest}-{year}'
    path = Path(root) / 'workbench/profiles' / f'{name}.json'
    if not path.is_file():
        raise ValueError(f'No verified profile for {name}; do not borrow another year. Add a sourced profile or use practice.')
    result = read_json(path)
    if result.get('contest') != contest or (contest != 'practice' and result.get('year') != year):
        raise ValueError('Profile identity mismatch.')
    return result


def entries(root):
    path = Path(root) / 'workbench/registry.json'
    return read_json(path) if path.exists() else {'schema_version': 1, 'projects': []}


def find_project(root, project_id):
    item = next((x for x in entries(root)['projects'] if x['id'] == project_id), None)
    if item is None:
        raise ValueError(f'Unknown project: {project_id}')
    path = inside(root, item['root'])
    return path, read_json(path / 'project.json')


def new_config(project_id, contest, year, work_lang, submit_lang, mode):
    return {
        'schema_version': 1, 'id': project_id,
        'contest': {'name': contest, 'year': year, 'problem': None, 'division': None},
        'mode': mode, 'lifecycle': 'NOT_STARTED',
        'languages': {'enabled': list(LANGS), 'working': work_lang, 'submission': submit_lang},
        'rules': {'status': 'NOT_VERIFIED', 'profile_id': 'practice' if contest == 'practice' else f'{contest}-{year}',
                  'reviewed_at': None, 'evidence': []},
        'paths': {'inputs': 'inputs', 'code': 'src', 'results': 'results', 'figures': 'figures',
                  'workflow': 'workflow_control', 'result_contract': 'results/claims.json',
                  'translations': 'paper/translations.json', 'terms': 'references/terms.csv'},
        'manuscript': {'authoritative_language': submit_lang, 'authoritative_source': None,
                       'derivatives': {'zh': None, 'en': None}},
        'deliverables': {'solution': None, 'support': None, 'ai_used': 'unknown', 'ai_details': None,
                         'ai_report_start': None, 'control_number': None},
        'submission': {'status': 'NOT_SUBMITTED', 'receipt': None},
    }


def init_project(root, project_id, contest, year, work_lang='zh', submit_lang=None, mode='prepare'):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,63}', project_id):
        raise ValueError('Project ID must use lowercase ASCII letters, digits and hyphens (1–64 chars).')
    if re.fullmatch(r'(?:con|prn|aux|nul|com[1-9]|lpt[1-9])', project_id):
        raise ValueError('Reserved Windows device name. Use a portable project ID such as practice-1.')
    prof = profile(root, contest, year)
    submit_lang = submit_lang or prof['default_submission_language']
    if work_lang not in LANGS or submit_lang not in LANGS:
        raise ValueError('Unsupported language.')
    if prof.get('required_submission_language') and submit_lang != prof['required_submission_language']:
        raise ValueError('Target contest requires English submission; use Chinese as working/companion language.')
    registry = entries(root)
    dest = inside(root, f'projects/{project_id}')
    if dest.exists() or any(x['id'] == project_id for x in registry['projects']):
        raise ValueError('Project already exists; initialization never overwrites existing work.')
    conf = new_config(project_id, contest, year, work_lang, submit_lang, mode)
    # Claim the directory exclusively before writing any files.
    dest.mkdir(parents=True, exist_ok=False)
    for relative in ['inputs/raw', 'src', 'results', 'figures/zh', 'figures/en', 'paper/zh', 'paper/en',
                     'references', 'workflow_control', 'submission']:
        (dest / relative).mkdir(parents=True, exist_ok=True)
    write_json(dest / 'project.json', conf)
    write_json(dest / 'results/claims.json', {'schema_version': 1, 'results': []})
    write_json(dest / 'paper/translations.json', {'schema_version': 1, 'artifacts': []})
    write_json(dest / 'workflow_control/state.json', {'schema_version': 1,
               'contest': conf['contest'], 'current_phase': 'PREPARATION', 'gates': {'G0': 'PENDING'},
               'completion_status': 'NOT_STARTED', 'next_action': 'Add complete problem and verify target rules.'})
    (dest / 'references/terms.csv').write_text('id,symbol,zh,en,unit\n', encoding='utf-8')
    (dest / 'AGENTS.md').write_text(
        '# Modeling project / 数模项目\n\n'
        'Read ../../AGENTS.md and ../../skills/modeling-workbench/SKILL.md first. '
        'project.json selects contest/year and working/submission languages. '
        'Inputs are read-only. Both language versions use the same results and one authoritative manuscript. '
        'This scaffold contains no completed computation or submission.\n', encoding='utf-8')
    registry['projects'].append({'id': project_id, 'root': dest.relative_to(Path(root).resolve()).as_posix(), 'kind': 'project'})
    write_json(Path(root) / 'workbench/registry.json', registry)
    return {'created': project_id, 'root': str(dest), 'status': 'NOT_STARTED'}


def discover(root):
    root = Path(root).resolve()
    found = []
    visited = {root}
    # Read only markers; backups are inventory exclusions, not projects to rewrite.
    def walk(folder):
        for child in sorted(folder.iterdir()):
            if not child.is_dir() or child.is_symlink() or child.name in EXCLUDED:
                continue
            resolved = child.resolve()
            if not resolved.is_relative_to(root) or resolved in visited:
                continue
            visited.add(resolved)
            if child.name.startswith(('恢复备份', '历史对话', 'tmp_', '_tmp')):
                continue
            if child.name in ('skills', 'workbench', 'work', 'results', 'figures'):
                continue
            if (child / 'project.json').is_file() or (child / 'workflow_control/state.json').is_file():
                found.append(child.relative_to(root).as_posix())
            walk(child)
    if (root / 'project.json').is_file() or (root / 'workflow_control/state.json').is_file():
        found.append('.')
    walk(root)
    registered = {x['root'] for x in entries(root)['projects']}
    return {'discovered_roots': found, 'unregistered_roots': [p for p in found if p not in registered],
            'excluded': sorted(EXCLUDED) + ['backups', 'chat exports', 'temporary/research directories']}


def check_project(root, project_id):
    base, conf = find_project(root, project_id)
    issues = []
    def issue(level, code, detail):
        issues.append({'level': level, 'code': code, 'detail': detail})
    try:
        prof = profile(root, conf['contest']['name'], conf['contest']['year'])
    except (ValueError, KeyError) as exc:
        issue('ERROR', 'PROFILE', str(exc))
        prof = {}
    langs = conf.get('languages', {})
    if set(langs.get('enabled', [])) != set(LANGS) or any(langs.get(k) not in LANGS for k in ['working', 'submission']):
        issue('ERROR', 'LANGUAGE_CONFIG', 'Both zh/en must be enabled and working/submission selected.')
    required = prof.get('required_submission_language')
    if required and langs.get('submission') != required:
        issue('ERROR', 'SUBMISSION_LANGUAGE', 'This contest requires English submission.')
    manuscript = conf.get('manuscript', {})
    if manuscript.get('authoritative_language') != langs.get('submission'):
        issue('ERROR', 'MANUSCRIPT_AUTHORITY', 'Authoritative manuscript language differs from submission language.')
    for key, value in conf.get('paths', {}).items():
        try:
            inside(base, value)
        except (ValueError, TypeError) as exc:
            issue('ERROR', 'PATH', f'{key}: {exc}')
    rules = conf.get('rules', {})
    if rules.get('profile_id') != prof.get('id'):
        issue('ERROR', 'RULE_PROFILE', 'Project rule profile and selected contest/year differ.')
    if rules.get('status') != 'VERIFIED':
        issue('PENDING', 'RULE_REVIEW', 'Shared profile exists; project-specific rule review is not verified.')
    elif not rules.get('reviewed_at') or not rules.get('evidence'):
        issue('ERROR', 'RULE_EVIDENCE', 'Verified rule status needs dated local snapshots and hashes.')
    for item in rules.get('evidence', []):
        try:
            path = inside(base, item['path'])
            if not item.get('url') or not item.get('sha256') or not path.is_file() or digest(path) != item['sha256']:
                issue('ERROR', 'RULE_EVIDENCE', 'Missing source/snapshot or stale rule hash.')
        except (KeyError, TypeError, ValueError) as exc:
            issue('ERROR', 'RULE_EVIDENCE', str(exc))
    contract_path = None
    try:
        contract_path = inside(base, conf['paths']['result_contract'])
        results = read_json(contract_path).get('results', []) if contract_path.is_file() else []
        ids = set()
        for result in results:
            rid = result.get('id')
            if not rid or rid in ids:
                issue('ERROR', 'RESULT_ID', 'Missing/duplicate stable result ID.')
            ids.add(rid)
            try:
                if isinstance(result.get('value'), bool) or not Decimal(str(result.get('value'))).is_finite():
                    raise InvalidOperation
            except InvalidOperation:
                issue('ERROR', 'RESULT_VALUE', f'{rid}: scalar value must be finite and language-neutral.')
            for field in ['value', 'unit', 'scope', 'source', 'source_sha256', 'verification']:
                if field not in result:
                    issue('ERROR', 'RESULT_CONTRACT', f'{rid}: missing {field}')
            if result.get('source'):
                source = inside(base, result['source'])
                if not source.is_file() or digest(source) != result.get('source_sha256'):
                    issue('ERROR', 'RESULT_STALE', f'{rid}: missing/changed computed output.')
                elif result.get('source_key') is not None:
                    actual = json_value(base, {'path':result['source'], 'key':result['source_key']})
                    if actual != Decimal(str(result['value'])):
                        issue('ERROR', 'RESULT_VALUE_MISMATCH', f'{rid}: registered scalar differs from its JSON source.')
            if result.get('verification') not in ['NOT_VERIFIED', 'PROVIDED', 'VERIFIED', 'FAIL', 'STALE']:
                issue('ERROR', 'RESULT_VERIFICATION', f'{rid}: invalid verification state.')
            elif result.get('verification') in ['FAIL', 'STALE']:
                issue('ERROR', 'RESULT_VERIFICATION', f'{rid}: recorded verification failed or is stale; repair before reuse.')
            elif result.get('verification') != 'VERIFIED':
                issue('PENDING', 'RESULT_VERIFICATION', f'{rid}: computed evidence has not passed verification.')
        if not results:
            issue('PENDING', 'RESULTS', 'No registered computed results; scaffold is not modeling evidence.')
    except (ValueError, KeyError, TypeError, InvalidOperation, IndexError, OSError) as exc:
        issue('ERROR', 'RESULT_CONTRACT', str(exc))
        ids = set()
    try:
        path = inside(base, conf['paths']['translations'])
        translations = read_json(path).get('artifacts', []) if path.is_file() else []
        for trans in translations:
            if trans.get('source_language') not in LANGS or trans.get('target_language') not in LANGS or trans.get('source_language') == trans.get('target_language'):
                issue('ERROR', 'TRANSLATION_LANGUAGE', 'Translation must connect different supported languages.')
            if trans.get('source_language') != manuscript.get('authoritative_language') or trans.get('source_path') != manuscript.get('authoritative_source'):
                issue('ERROR', 'TRANSLATION_AUTHORITY', 'Translation must derive from the selected authoritative manuscript.')
            if contract_path is None or not contract_path.is_file() or digest(contract_path) != trans.get('result_contract_sha256'):
                issue('ERROR', 'TRANSLATION_STALE', 'Result contract changed or is not bound to this translation.')
            for side in ['source', 'target']:
                artifact = inside(base, trans[f'{side}_path'])
                if not artifact.is_file() or digest(artifact) != trans.get(f'{side}_sha256'):
                    issue('ERROR', 'TRANSLATION_STALE', f'{side} changed or missing; regenerate/review translation.')
            if not set(trans.get('result_ids', [])).issubset(ids):
                issue('ERROR', 'TRANSLATION_RESULTS', 'Translation refers to unknown result IDs.')
            if trans.get('review_status') != 'HUMAN_REVIEWED':
                issue('PENDING', 'TRANSLATION_REVIEW', 'Hash binding does not establish translation accuracy.')
        if not translations:
            issue('PENDING', 'TRANSLATIONS', 'No bilingual manuscript pair registered; language support is available, not completed.')
    except (ValueError, KeyError, TypeError) as exc:
        issue('ERROR', 'TRANSLATION', str(exc))
    source = manuscript.get('authoritative_source')
    if not source:
        issue('PENDING', 'MANUSCRIPT', 'No authoritative manuscript selected.')
    else:
        try:
            if not inside(base, source).is_file():
                issue('ERROR', 'MANUSCRIPT', 'Selected manuscript is missing.')
        except ValueError as exc:
            issue('ERROR', 'MANUSCRIPT', str(exc))
    deliver = conf.get('deliverables', {})
    for role in ['solution', 'support', 'ai_details']:
        if not deliver.get(role):
            continue
        try:
            file = inside(base, deliver[role])
            if not file.is_file():
                issue('ERROR', 'DELIVERABLE_MISSING', f'{role}: file missing.')
                continue
            spec = prof.get('solution' if role == 'solution' else 'support', {})
            if role == 'support' and not spec.get('accepted', True):
                issue('ERROR', 'UNACCEPTED_SUPPORT', 'MCM/ICM accepts a single PDF, not a supporting code archive.')
            if role != 'ai_details' and file.suffix.lower() not in spec.get('formats', [file.suffix.lower()]):
                issue('ERROR', 'DELIVERABLE_FORMAT', f'{role}: invalid file format.')
            limit = spec.get('max_bytes')
            if limit and (file.stat().st_size > limit if spec.get('size_inclusive') else file.stat().st_size >= limit):
                issue('ERROR', 'DELIVERABLE_SIZE', f'{role}: size violates profile limit.')
            if role == 'solution' and prof.get('contest') == 'mcm-icm':
                number = deliver.get('control_number')
                if not number or not re.fullmatch(r'\d+', str(number)) or file.name != f'{number}.pdf':
                    issue('ERROR', 'CONTROL_FILENAME', 'Set numeric control_number and name the PDF accordingly.')
        except (ValueError, TypeError) as exc:
            issue('ERROR', 'DELIVERABLE_PATH', str(exc))
    if not deliver.get('solution'):
        issue('PENDING', 'SOLUTION', 'No final solution registered.')
    if deliver.get('ai_used') not in ['yes', 'no']:
        issue('PENDING', 'AI_DISCLOSURE', 'AI use must be truthfully resolved before final delivery.')
    if prof.get('contest') == 'mcm-icm' and deliver.get('ai_details'):
        issue('ERROR', 'AI_PLACEMENT', 'Put the COMAP AI report in the solution PDF, not a separate submission file.')
    if prof.get('contest') == 'mcm-icm' and deliver.get('solution'):
        if deliver.get('ai_used') == 'yes' and (not isinstance(deliver.get('ai_report_start'), int) or isinstance(deliver.get('ai_report_start'), bool) or deliver['ai_report_start'] < 2):
            issue('ERROR', 'AI_BOUNDARY', 'AI use requires the actual first trailing report page; then run PDF preflight.')
        if deliver.get('ai_used') == 'no' and deliver.get('ai_report_start') is not None:
            issue('ERROR', 'AI_BOUNDARY', 'AI boundary contradicts no-AI declaration.')
    if prof.get('contest') == 'cumcm' and deliver.get('ai_used') == 'yes' and not deliver.get('ai_details'):
        issue('PENDING', 'AI_DETAILS', 'Required AI工具使用详情.pdf must be included in supporting materials.')
    prior = {}
    checkpoint_status = 'NOT_VERIFIED'
    try:
        directory = Path(conf.get('paths', {}).get('workflow', 'workflow_control'))
        state = inside(base, directory / 'state.json')
        if state.is_file():
            record = read_json(state)
            if not isinstance(record, dict) or not isinstance(record.get('contest', {}), dict):
                raise ValueError('Expected a workflow state object with a valid contest section')
            prior = record
        checkpoint = prior.get('checkpoint')
        if (isinstance(checkpoint, dict) and checkpoint.get('path')
                and re.fullmatch('[0-9a-fA-F]{64}', str(checkpoint.get('hash', '')))):
            file = inside(base, checkpoint['path'])
            if file.is_file() and digest(file) == checkpoint['hash'].lower():
                checkpoint_status = 'VERSION_MATCH'
            else:
                checkpoint_status = 'STALE'
                issue('ERROR', 'CHECKPOINT_STALE', checkpoint['path'])
    except (OSError, KeyError, TypeError, ValueError) as exc:
        issue('ERROR', 'WORKFLOW_STATE', str(exc))
    if prior.get('contest') and prior['contest'].get('name') not in [conf.get('contest', {}).get('name'), '全国大学生数学建模竞赛' if conf.get('contest', {}).get('name') == 'cumcm' else None]:
        issue('ERROR', 'STATE_CONTEST', 'Workflow state and project contest differ; reconcile before reusing gates.')
    if prior.get('contest') and str(prior['contest'].get('year')) != str(conf.get('contest', {}).get('year')):
        issue('ERROR', 'STATE_YEAR', 'Workflow state and project year differ; old gates cannot migrate to another year.')
    def normalized_problem(value):
        return str(value).strip().upper().replace('题', '').replace(' ', '')
    prior_problem = prior.get('contest', {}).get('problem')
    current_problem = conf.get('contest', {}).get('problem')
    if prior_problem and current_problem and normalized_problem(prior_problem) != normalized_problem(current_problem):
        issue('ERROR', 'STATE_PROBLEM', 'Workflow state and problem letter differ; old task gates cannot migrate.')
    if conf.get('submission', {}).get('status') == 'SUBMISSION_CONFIRMED':
        receipt = conf['submission'].get('receipt')
        try:
            proof = inside(base, receipt)
            if not proof.is_file() or not proof.stat().st_size or digest(proof) != conf['submission'].get('receipt_sha256'):
                raise ValueError('Expected a nonempty local receipt file and matching receipt_sha256.')
        except (OSError, TypeError, ValueError) as exc:
            issue('ERROR', 'SUBMISSION_RECEIPT', str(exc))
    for comparison in conf.get('consistency_checks', []):
        try:
            a, b = json_value(base, comparison['left']), json_value(base, comparison['right'])
            tolerance = Decimal(str(comparison['absolute_tolerance']))
            if not tolerance.is_finite() or tolerance < 0:
                raise ValueError('Tolerance must be finite and nonnegative.')
            if abs(a-b) > tolerance:
                issue('ERROR', 'CROSS_RESULT_MISMATCH', f"{comparison['id']}: difference {abs(a-b)} exceeds {tolerance}; reconcile versions before reusing checks.")
        except (ValueError, KeyError, TypeError, InvalidOperation, IndexError, OSError) as exc:
            issue('ERROR', 'CONSISTENCY_CHECK', str(exc))
    for relative in conf.get('asset_integrity', []):
        try:
            asset = inside(base, relative)
            if not asset.is_file():
                issue('ERROR', 'ASSET_MISSING', relative)
            elif asset.suffix.lower() == '.png':
                with asset.open('rb') as f:
                    prefix = f.read(24)
                if len(prefix) < 24 or prefix[:8] != b'\x89PNG\r\n\x1a\n' or prefix[12:16] != b'IHDR':
                    issue('ERROR', 'ASSET_INVALID', f'{relative}: invalid PNG signature/header.')
            elif asset.suffix.lower() == '.svg':
                if ET.parse(asset).getroot().tag.split('}')[-1] != 'svg':
                    issue('ERROR', 'ASSET_INVALID', f'{relative}: not an SVG root.')
        except (ValueError, OSError, ET.ParseError) as exc:
            issue('ERROR', 'ASSET_INVALID', f'{relative}: {exc}')
    if conf.get('legacy_input_manifest'):
        try:
            for item in read_json(inside(base, conf['legacy_input_manifest'])).get('input_files', []):
                original = Path(item['path']).resolve()
                if not original.is_relative_to(base):
                    issue('PENDING', 'LEGACY_INPUT_EXTERNAL', 'Historical input is outside project; not accessed.')
                elif not original.is_file():
                    issue('PENDING', 'LEGACY_INPUT_MISSING', str(original.relative_to(base)))
                elif digest(original).lower() != item.get('sha256', '').lower():
                    issue('ERROR', 'LEGACY_INPUT_CHANGED', str(original.relative_to(base)))
        except (ValueError, OSError, KeyError, TypeError) as exc:
            issue('ERROR', 'LEGACY_INPUT_MANIFEST', str(exc))
    if conf.get('paths', {}).get('evidence_ledger'):
        # Fast stale-file detection without importing optional PDF packages.
        try:
            ledger = read_json(inside(base, conf['paths']['evidence_ledger']))
            versions = ledger['sha256']
            if not isinstance(versions, dict) or not versions or ledger['spec'] not in versions:
                raise ValueError('Missing frozen artifact map.')
            for name in [conf['paths']['result_contract'], manuscript.get('authoritative_source'), deliver.get('solution')]:
                if name and name not in versions:
                    issue('ERROR', 'UNBOUND_ARTIFACT', name)
            for name, expected in versions.items():
                path = inside(base, name)
                if not path.is_file() or digest(path) != expected:
                    issue('ERROR', 'STALE_ARTIFACT', name)
        except (OSError, TypeError, KeyError, ValueError) as exc:
            issue('ERROR', 'EVIDENCE_LEDGER', str(exc))
    verdict = 'FAIL' if any(x['level'] == 'ERROR' for x in issues) else 'PENDING' if issues else 'CONFIG_CHECKS_PASS'
    return {'id': project_id, 'root': str(base), 'contest': conf.get('contest'), 'languages': langs,
            'mode': conf.get('mode'), 'lifecycle': conf.get('lifecycle'), 'config_status': verdict,
            'prior_workflow_completion': prior.get('completion_status', 'NOT_VERIFIED'),
            'workflow': {'phase': prior.get('current_phase'), 'recorded_gates': prior.get('gates', {}),
                         'checkpoint': checkpoint_status, 'recorded_next_action': prior.get('next_action'),
                         'repair_before_resuming': [x for x in issues if x['level'] == 'ERROR']},
            'submission_status': ('NOT_VERIFIED' if any(x['code'] == 'SUBMISSION_RECEIPT' for x in issues)
                                  else conf.get('submission', {}).get('status', 'NOT_SUBMITTED')),
            'full_compliance': 'NOT_VERIFIED', 'issues': issues,
            'manual_checks': ['Current official/local rules and deadlines', 'Mathematics and source data',
                              'Bilingual semantic/number/unit consistency', 'Every rendered page and anonymity',
                              'AI disclosure and supporting archive contents', 'Actual team review/platform receipt']}


DOCTOR_MODULES = ('numpy', 'scipy', 'pandas', 'matplotlib', 'sklearn', 'pdfplumber', 'docx', 'pytest')
DOCTOR_EXECUTABLES = ('xelatex', 'latexmk', 'pandoc', 'soffice', 'pdftoppm')


def probe_module(name):
    """Import a module to prove it is usable; presence on disk is not enough.

    A half-installed package (for example scipy without numpy) is found by
    find_spec but raises on import, so reporting it as available would tell the
    user a toolchain works when every later command will fail.
    """
    try:
        module = importlib.import_module(name)
    except ImportError as exc:
        try:
            present = importlib.util.find_spec(name) is not None
        except (ImportError, ValueError):
            present = False
        return {'status': 'BROKEN' if present else 'MISSING', 'detail': str(exc)}
    except Exception as exc:
        return {'status': 'BROKEN', 'detail': f'{type(exc).__name__}: {exc}'}
    return {'status': 'OK', 'detail': None, 'version': getattr(module, '__version__', None)}


def doctor():
    details = {name: probe_module(name) for name in DOCTOR_MODULES}
    executables = {name: shutil.which(name) for name in DOCTOR_EXECUTABLES}
    return {'python': sys.version.split()[0], 'executable_path': sys.executable,
            'modules': {name: item['status'] == 'OK' for name, item in details.items()},
            'module_details': details,
            'repair': {'optional_packages': [sys.executable, '-m', 'pip', 'install', '-r',
                                             str(DEFAULT_ROOT / 'workbench/requirements-optional.txt')],
                       'broken_imports': 'Inspect module_details and run python -m pip check in this interpreter.',
                       'documents': 'Install external tools separately. Export a real document and inspect each page.'},
            'executables': executables,
            'blocking': {'modules_missing': [n for n, i in details.items() if i['status'] == 'MISSING'],
                         'modules_broken': [n for n, i in details.items() if i['status'] == 'BROKEN'],
                         'executables_missing': [n for n, p in executables.items() if not p]},
            'status': 'AVAILABILITY_ONLY_NOT_A_COMPILE_OR_RENDER_TEST'}


def doctor_exit_code(report, strict=False):
    """BROKEN always fails; missing optional pieces only fail under --strict.

    A missing module is an uninstalled optional package and a missing executable
    is an absent external tool, so neither proves the workbench is unusable. A
    BROKEN module was installed and cannot be imported, which breaks any later
    command that needs it and must not be reported as a healthy environment.
    """
    blocking = report['blocking']
    if blocking['modules_broken']:
        return 1
    if strict and (blocking['modules_missing'] or blocking['executables_missing']):
        return 1
    return 0


LINK_ROOTS = ('README.md', 'AGENTS.md', '使用指南.md', 'workbench', 'skills')
LOCAL_ONLY = ('work/', 'projects/', 'workbench/registry.json', 'workbench/rule-evidence/')
LINK_PATTERN = re.compile(r'!?\[[^\]]*\]\(([^)\s]+)\)')
SKIP_SCHEMES = ('http://', 'https://', 'mailto:', 'tel:', 'data:', 'file:')
LINK_SKIP_DIRS = {'__pycache__', '.pytest_cache', '.git', 'node_modules', '.venv'}


def _markdown_files(root, relative):
    path = inside(root, relative)
    if path.is_file():
        return [path] if path.suffix.lower() == '.md' else []
    if not path.is_dir():
        raise ValueError(f'No such document or directory: {relative}')
    return [p for p in path.rglob('*.md') if not LINK_SKIP_DIRS.intersection(p.parts)
            and p.resolve().is_relative_to(Path(root).resolve())
            and not p.relative_to(Path(root).resolve()).as_posix().startswith(LOCAL_ONLY)]


def linkcheck(root, paths=None):
    """Check relative links in the workbench's own published documents.

    A link into work/ or projects/ points at author-local material that is never
    published, so it is reported separately instead of failing the check. Links
    inside skill-bundled third-party references are out of scope unless named
    explicitly, because those documents are maintained upstream.
    """
    root = Path(root).resolve()
    if paths:
        selected = list(paths)  # Explicit targets must exist; a typo is an error.
    else:
        selected = [relative for relative in LINK_ROOTS if (root / relative).exists()]
    files = sorted({p for relative in selected for p in _markdown_files(root, relative)})
    missing, local_only, checked = [], [], 0
    for doc in files:
        text = doc.read_text(encoding='utf-8', errors='replace')
        for match in LINK_PATTERN.finditer(text):
            target = match.group(1).split('#')[0].strip()
            if not target or target.startswith(SKIP_SCHEMES) or '://' in target:
                continue
            if '.' not in target and '/' not in target:
                continue  # Notation such as x-x_0 is not a path.
            checked += 1
            resolved = (doc.parent / target).resolve()
            if resolved.is_relative_to(root) and resolved.exists():
                continue
            if resolved.is_relative_to(root):
                relative = resolved.relative_to(root).as_posix()
            else:
                relative = target
            record = {'doc': doc.relative_to(root).as_posix(), 'target': target}
            if relative.startswith(LOCAL_ONLY):
                local_only.append(record)
            else:
                missing.append(record)
    return {'scope': selected, 'files': len(files), 'links': checked,
            'missing': missing, 'local_only': local_only,
            'status': 'LINKCHECK_PASS' if not missing else 'LINKCHECK_FAIL'}


def register_result(root, project_id, result_id, source, keys, unit, scope, replace=False):
    base, conf = find_project(root, project_id)
    source_path = inside(base, source)
    contract = inside(base, conf['paths']['result_contract'])
    if source_path == contract:
        raise ValueError('A result contract cannot be its own computed source.')
    if not result_id or not unit or not scope:
        raise ValueError('Result ID, unit and scope are required.')
    value = json_value(base, {'path':source, 'key':keys})
    data = read_json(contract) if contract.is_file() else {'schema_version':1, 'results':[]}
    if not isinstance(data, dict) or not isinstance(data.get('results'), list):
        raise ValueError('Selected result contract is not a results registry; refusing to overwrite another JSON artifact.')
    existing = [r for r in data.get('results', []) if r.get('id') == result_id]
    if existing and not replace:
        raise ValueError('Result ID exists. Use --replace only after reviewing the new source; translations will become stale.')
    record = {'id':result_id, 'value':str(value), 'unit':unit, 'scope':scope, 'source':source,
              'source_key':keys, 'source_sha256':digest(source_path), 'verification':'PROVIDED',
              'note':'Registered from an existing JSON output; registration is not execution or independent verification.'}
    data['results'] = [r for r in data.get('results', []) if r.get('id') != result_id] + [record]
    write_json(contract, data)
    return {'registered':result_id, 'value':str(value), 'verification':'PROVIDED',
            'translation_effect':'Existing bindings to the result-contract hash must be reviewed.'}


def bind_translation(root, project_id, target, target_language, result_ids, refresh=False):
    base, conf = find_project(root, project_id)
    manuscript = conf['manuscript']
    source = manuscript.get('authoritative_source')
    language = manuscript.get('authoritative_language')
    if not source or language not in LANGS:
        raise ValueError('Select an authoritative manuscript in project.json first.')
    if target_language not in LANGS or target_language == language:
        raise ValueError('Target must use the other supported language.')
    source_path, target_path = inside(base, source), inside(base, target)
    if source_path == target_path or not source_path.is_file() or not target_path.is_file():
        raise ValueError('Source and target must be distinct existing files; no manuscript is generated by this command.')
    contract = inside(base, conf['paths']['result_contract'])
    ids = {r['id'] for r in read_json(contract).get('results', [])}
    if not set(result_ids).issubset(ids):
        raise ValueError('Unknown result ID; register evidence first.')
    manifest = inside(base, conf['paths']['translations'])
    if manifest in [source_path, target_path, contract]:
        raise ValueError('Translation manifest cannot overwrite an artifact or result contract.')
    data = read_json(manifest) if manifest.is_file() else {'schema_version':1, 'artifacts':[]}
    if not isinstance(data, dict) or not isinstance(data.get('artifacts'), list):
        raise ValueError('Selected translation manifest is not an artifacts registry; refusing to overwrite another artifact.')
    matches = [r for r in data.get('artifacts', []) if r.get('target_path') == target]
    if matches and not refresh:
        raise ValueError('A binding already exists; --refresh resets review to pending after version changes.')
    record = {'source_language':language, 'source_path':source, 'source_sha256':digest(source_path),
              'target_language':target_language, 'target_path':target, 'target_sha256':digest(target_path),
              'result_contract_sha256':digest(contract), 'result_ids':sorted(set(result_ids)),
              'review_status':'HUMAN_REVIEW_PENDING'}
    data['artifacts'] = [r for r in data.get('artifacts', []) if r.get('target_path') != target] + [record]
    write_json(manifest, data)
    return {'bound':target, 'review_status':'HUMAN_REVIEW_PENDING',
            'scope':'Version registration only; no translation or semantic verification performed.'}


def main():
    # Windows runners may start with a non-UTF-8 stdout (for example cp1252).
    # Reports contain Chinese document names, so leaving the default encoding
    # makes print() raise UnicodeEncodeError and turns a successful check into
    # a misleading "error" with exit code 2.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=DEFAULT_ROOT)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('discover')
    doctor_cmd = sub.add_parser('doctor')
    doctor_cmd.add_argument('--strict', action='store_true',
                            help='Also fail when optional modules or external tools are missing.')
    sub.add_parser('list')
    link_cmd = sub.add_parser('linkcheck')
    link_cmd.add_argument('--path', action='append', default=[],
                          help='Document or directory to check; repeatable. Defaults to the entry documents, skills/ and workbench/.')
    init = sub.add_parser('init')
    init.add_argument('id')
    init.add_argument('--contest', choices=['cumcm', 'mcm-icm', 'practice'], required=True)
    init.add_argument('--year', type=int, required=True)
    init.add_argument('--working-language', choices=LANGS, default='zh')
    init.add_argument('--submission-language', choices=LANGS)
    init.add_argument('--mode', choices=['prepare', 'practice', 'live', 'review'], default='prepare')
    check = sub.add_parser('check')
    check.add_argument('id', nargs='?')
    check.add_argument('--all', action='store_true')
    check.add_argument('--output', type=Path)
    result = sub.add_parser('result-add')
    result.add_argument('id')
    result.add_argument('--result-id',required=True)
    result.add_argument('--source',required=True)
    result.add_argument('--key',action='append',required=True)
    result.add_argument('--unit',required=True)
    result.add_argument('--scope',required=True)
    result.add_argument('--replace',action='store_true')
    bind = sub.add_parser('bind-translation')
    bind.add_argument('id')
    bind.add_argument('--target',required=True)
    bind.add_argument('--target-language',choices=LANGS,required=True)
    bind.add_argument('--result-id',action='append',default=[])
    bind.add_argument('--refresh',action='store_true')
    experiment = sub.add_parser('experiment-check')
    experiment.add_argument('id')
    experiment.add_argument('--contract',required=True,help='Existing project-relative experiment JSON')
    experiment.add_argument('--report-language',choices=LANGS)
    solution = sub.add_parser('solution-check', help='Backtest forecasts, solve tours, check plans, predictions and paper values')
    solution.add_argument('id')
    solution.add_argument('--contract', required=True, help='Project-relative JSON model and evidence paths')
    solution.add_argument('--report-language', choices=LANGS)
    scenario = sub.add_parser('scenario-check', help='Compare inventory policies under paired demand draws')
    scenario.add_argument('id')
    scenario.add_argument('--spec', required=True, help='Project-relative demand and policy JSON')
    pdf = sub.add_parser('pdf-check', help='Preflight the actual PDF configured for MCM/ICM 2027')
    pdf.add_argument('id')
    pdf.add_argument('--ai-tool', action='append', default=[], help='Check each declared tool in three sections')
    plan = sub.add_parser('plan-check', help='Check question dependencies, input versions and availability')
    plan.add_argument('id')
    plan.add_argument('--plan', default='workflow_control/plan.json')
    freeze = sub.add_parser('evidence-freeze', help='Pin checked result, CSV, figure and manuscript versions')
    freeze.add_argument('id')
    freeze.add_argument('--spec', required=True)
    freeze.add_argument('--output', required=True)
    evidence = sub.add_parser('evidence-check', help='Recheck project claims against the frozen ledger')
    evidence.add_argument('id')
    evidence.add_argument('--ledger', help='Project-relative ledger, defaults to the configured evidence ledger')
    practice = sub.add_parser('practice', help='Run or resume the synthetic inventory exercise')
    practice.add_argument('id')
    practice.add_argument('--run', default='v1', help='Immutable version such as v1 or v2')
    practice.add_argument('--through', choices=['solve', 'paper', 'pdf', 'verify'], default='verify')
    practice.add_argument('--status', action='store_true', help='Read-only checkpoint and stale-file check')
    tour = sub.add_parser('tour-run', help='Resume or independently verify a time-limited directed tour')
    tour.add_argument('id')
    tour.add_argument('--contract', required=True, help='Project-relative tour contract')
    tour.add_argument('--run', default='v1')
    tour.add_argument('--seconds', type=float, default=5.0, help='Search budget for this invocation')
    tour.add_argument('--nodes', type=int, help='Optional deterministic search node budget')
    tour_mode = tour.add_mutually_exclusive_group()
    tour_mode.add_argument('--status', action='store_true', help='Read-only checkpoint validation')
    tour_mode.add_argument('--verify', action='store_true', help='Independent read-only verification')
    args = parser.parse_args()
    root = args.workspace.resolve()
    try:
        if args.command == 'init':
            result = init_project(root, args.id, args.contest, args.year, args.working_language, args.submission_language, args.mode)
        elif args.command == 'discover':
            result = discover(root)
        elif args.command == 'doctor':
            result = doctor()
        elif args.command == 'linkcheck':
            result = linkcheck(root, args.path)
        elif args.command == 'list':
            result = entries(root)
        elif args.command == 'result-add':
            result = register_result(root,args.id,args.result_id,args.source,args.key,args.unit,args.scope,args.replace)
        elif args.command == 'bind-translation':
            result = bind_translation(root,args.id,args.target,args.target_language,args.result_id,args.refresh)
        elif args.command == 'tour-run':
            from timed_tour import run_tour
            base, _ = find_project(root, args.id)
            result = run_tour(base, args.contract, args.run, args.seconds, args.nodes, args.status, args.verify)
        elif args.command == 'practice':
            from practice import inventory
            result = inventory(root, args.id, args.run, args.through, args.status)
        elif args.command in ('evidence-check', 'evidence-freeze'):
            from evidence import check_evidence, freeze_evidence
            base, conf = find_project(root, args.id)
            if args.command == 'evidence-freeze':
                result = freeze_evidence(base, conf, args.spec, args.output)
            else:
                ledger = args.ledger or conf['paths'].get('evidence_ledger', 'workflow_control/evidence-ledger.json')
                result = check_evidence(base, conf, ledger)
        elif args.command == 'plan-check':
            from planning import check_plan
            base, conf = find_project(root, args.id)
            result = check_plan(base, args.plan)
        elif args.command == 'pdf-check':
            from delivery import inspect_project_pdf
            base, conf = find_project(root, args.id)
            result = inspect_project_pdf(base, conf, args.ai_tool)
        elif args.command == 'scenario-check':
            from scenarios import check_scenario
            base, conf = find_project(root, args.id)
            result = check_scenario(base, args.spec)
        elif args.command in ('experiment-check', 'solution-check'):
            base,conf=find_project(root,args.id)
            language = args.report_language or conf['languages']['working']
            if args.command == 'solution-check':
                from solutions import check_solution
                result = check_solution(base, args.contract, conf, language)
            else:
                from experiments import check_experiments
                result = check_experiments(base, args.contract, language)
            result['project']={'id':args.id,'contest':conf['contest'],'languages':conf['languages']}
        else:
            if bool(args.id) == args.all:
                parser.error('Select exactly one project ID or --all.')
            selected = [x['id'] for x in entries(root)['projects']] if args.all else [args.id]
            result = [check_project(root, pid) for pid in selected]
            if args.output:
                output = inside(root, args.output)
                if output.suffix.lower() != '.json' or output.exists():
                    raise ValueError('Report output must be a new .json file inside the workspace; never overwrite inputs/configs.')
                write_json(output, {'scope': 'LIMITED_CONFIG_CHECK', 'projects': result})
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.command == 'doctor':
            return doctor_exit_code(result, args.strict)
        if args.command == 'linkcheck':
            return 1 if result['missing'] else 0
        return 1 if ((isinstance(result, list) and any(x.get('config_status') == 'FAIL' for x in result))
                     or (isinstance(result, dict) and result.get('status') == 'FAIL')) else 0
    except (ValueError, OSError, KeyError, TypeError, InvalidOperation, IndexError) as exc:
        print(json.dumps({'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
