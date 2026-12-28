"""Run workbench tests with version-bound evidence; never reuse a prior green result."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'workbench'))
import manage


def tracked_files(root):
    root = Path(root)
    paths = list((root/'workbench').glob('*.py'))
    paths += [p for p in (root/'workbench/tests').rglob('*') if p.is_file()
              and not {'__pycache__','.pytest_cache'}.intersection(p.parts)]
    paths += [p for p in (root/'workbench/examples').rglob('*') if p.is_file()
              and not {'__pycache__','.pytest_cache'}.intersection(p.parts)]
    for name in ['README.md', 'AGENTS.md', '使用指南.md', 'workbench/使用指南.md', 'workbench/UPGRADE.md', 'utils/plot_style.py',
                 'workbench/requirements-optional.txt', '.github/workflows/ci.yml']:
        if (root/name).is_file():
            paths.append(root/name)
    paths += list((root/'workbench/profiles').rglob('*.json'))
    for directory in [root/'skills', root/'.agents/skills/math-modeling']:
        paths += [p for p in directory.rglob('*') if p.is_file()
                  and p.suffix in {'.py', '.md', '.json', '.yaml'}
                  and p.name != 'skill-stack-manifest.json'
                  and not {'__pycache__', '.pytest_cache'}.intersection(p.parts)]
    for directory in [root,root/'workbench']:
        for name in ['pytest.ini','.pytest.ini','pyproject.toml','tox.ini','setup.cfg','conftest.py']:
            path=directory/name
            if path.is_file(): paths.append(path)
    return sorted(set(paths))


def version_hashes(root):
    return {p.relative_to(root).as_posix():manage.digest(p) for p in tracked_files(root)}


def evidence_status(root, directory):
    """Validate recorded command completion, XML identity and current code identity."""
    directory = Path(directory)
    record_path = directory/'test-run.json'
    if not record_path.is_file():
        return {'status':'NOT_VERIFIED', 'reason':'No version-bound test-run.json. Run verify.py for this revision.'}
    try:
        record = manage.read_json(record_path)
        xml = directory/'behavior-tests.xml'
        if record.get('status') == 'RUNNING':
            return {'status':'INCOMPLETE','recorded_status':'RUNNING',
                    'reason':'No completion evidence yet. Check the live process separately; this record alone does not prove liveness or failure.'}
        if record.get('status') != 'PASS' or record.get('exit_code') != 0:
            return {'status':'FAIL', 'reason':'Recorded test command did not complete successfully.'}
        if record.get('versions_before') != record.get('versions_after'):
            return {'status':'STALE', 'reason':'Files changed during the test run.'}
        if version_hashes(root) != record.get('versions_after'):
            return {'status':'STALE', 'reason':'Current code, profiles or tests differ from the tested revision.'}
        if not xml.is_file() or manage.digest(xml) != record.get('test_xml_sha256'):
            return {'status':'STALE', 'reason':'JUnit evidence is missing or has changed.'}
        suites = ET.parse(xml).getroot().findall('testsuite')
        counts = {key:sum(int(s.get(key,0)) for s in suites) for key in ['tests','failures','errors','skipped']}
        if counts != record.get('counts') or counts['tests'] < 1 or counts['failures'] or counts['errors']:
            return {'status':'FAIL', 'reason':'JUnit counts do not support the recorded result.'}
        log = directory/'test-command.log'
        if not log.is_file() or manage.digest(log) != record.get('log_sha256'):
            return {'status':'STALE', 'reason':'Command log is missing or has changed.'}
        return {'status':'PASS', 'counts':counts, 'record_sha256':manage.digest(record_path),
                'scope':record['scope'], 'command':record['command'], 'versions':record['versions_after']}
    except (OSError, KeyError, TypeError, ValueError, ET.ParseError) as exc:
        return {'status':'NOT_VERIFIED', 'reason':f'Invalid test evidence: {exc}'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-dir', required=True, help='New workspace-relative evidence directory')
    args = parser.parse_args()
    try:
        out = manage.inside(ROOT, args.evidence_dir)
        if out.exists():
            raise ValueError('Evidence directory already exists. Use a new run directory; prior evidence is immutable.')
        out.mkdir(parents=True)
        command = [sys.executable, '-X', 'utf8', '-m', 'pytest',
                   str(ROOT/'workbench/tests'),
                   '-q', '-c', str(ROOT/'workbench/pytest.ini'), f'--confcutdir={ROOT}',
                   '-p', 'no:cacheprovider', f'--junitxml={out / "behavior-tests.xml"}']
        record = {'status':'RUNNING', 'started_at':datetime.now(timezone.utc).isoformat(),
                  'command':command, 'versions_before':version_hashes(ROOT),
                  'scope':'Workbench tests and synthetic practice exports, including limited COMAP PDF preflight. No contest submission.'}
        manage.write_json(out/'test-run.json', record)
        with (out/'test-command.log').open('w',encoding='utf-8') as stream:
            process = subprocess.run(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,text=True,encoding='utf-8')
        record.update(exit_code=process.returncode, finished_at=datetime.now(timezone.utc).isoformat(),
                      versions_after=version_hashes(ROOT), log_sha256=manage.digest(out/'test-command.log'))
        xml=out/'behavior-tests.xml'
        if xml.is_file():
            record['test_xml_sha256']=manage.digest(xml)
            suites=ET.parse(xml).getroot().findall('testsuite')
            record['counts']={key:sum(int(s.get(key,0)) for s in suites) for key in ['tests','failures','errors','skipped']}
        record['status']='PASS' if process.returncode==0 and record['versions_before']==record['versions_after'] else 'FAIL'
        manage.write_json(out/'test-run.json',record)
        result=evidence_status(ROOT,out)
        print(json.dumps({k:v for k,v in result.items() if k not in ['versions','command']},ensure_ascii=False))
        return 0 if result['status']=='PASS' else 1
    except (ValueError,OSError,ET.ParseError) as exc:
        print(json.dumps({'error':str(exc)},ensure_ascii=False),file=sys.stderr)
        return 2


if __name__=='__main__':
    sys.exit(main())
