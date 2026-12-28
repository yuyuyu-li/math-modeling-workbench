"""Refresh workbench verification reports and skill hashes from observable checks."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import argparse
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'workbench'))
import manage
import verify


def tree(folder):
    return {p.relative_to(folder).as_posix():manage.digest(p) for p in sorted(folder.rglob('*'))
            if p.is_file() and not p.is_symlink()
            and not {'__pycache__', '.pytest_cache', '.venv', 'rule-evidence'}.intersection(p.parts)
            and p.name != 'registry.json' and not p.name.startswith(('.env', '.workbench-'))}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-dir',required=True,help='Workspace-relative directory produced by verify.py')
    parser.add_argument('--review-record',help='Optional workspace-relative independent review record; attachment is not a new review')
    parser.add_argument('--validator', type=Path, help='Path to skill-creator quick_validate.py')
    args=parser.parse_args()
    OUT=manage.inside(ROOT,args.evidence_dir)
    proof=verify.evidence_status(ROOT,OUT)
    if proof['status']!='PASS':
        print(json.dumps({'verification':proof,'manifest_updated':False},ensure_ascii=False))
        return 1
    independent={'status':'NOT_VERIFIED','note':'No independent review record attached for this refresh.'}
    if args.review_record:
        record_path=manage.inside(ROOT,args.review_record)
        if not record_path.is_file():
            raise ValueError('Independent review record does not exist.')
        independent={'status':'RECORD_ATTACHED','path':args.review_record,'sha256':manage.digest(record_path),
                     'note':'Attachment preserves an existing review; read it for scope. Refresh does not perform a review.'}
    skills=['modeling-workbench','cumcm-champion-workflow','modeling-paper-editor','mcm-icm-preparation']
    codex_directory = Path(os.environ.get('CODEX_HOME', str(Path.home()/'.codex')))
    validator = args.validator or codex_directory/'skills/.system/skill-creator/scripts/quick_validate.py'
    if not validator.is_file():
        print(json.dumps({'manifest_updated': False, 'error': 'Skill validator unavailable. Pass --validator with quick_validate.py.'}))
        return 1
    structural=[]
    links=[]
    for name in skills:
        proc=subprocess.run([sys.executable,'-X','utf8',str(validator),str(ROOT/'skills'/name)],capture_output=True,text=True,encoding='utf-8')
        structural.append({'skill':name,'exit_code':proc.returncode,'stdout':proc.stdout.strip(),'stderr':proc.stderr.strip()})
        for file in (ROOT/'skills'/name).rglob('*.md'):
            for target in re.findall(r'\]\(([^)]+)\)',file.read_text(encoding='utf-8')):
                if '://' in target or target.startswith('#'): continue
                dest = (file.parent / target.split('#')[0]).resolve()
                if dest.is_relative_to(ROOT) and dest.relative_to(ROOT).as_posix().startswith(manage.LOCAL_ONLY):
                    continue
                if not dest.is_relative_to(ROOT) or not dest.exists():
                    links.append({'file':str(file.relative_to(ROOT)),'target':target})
    projects=[manage.check_project(ROOT,p['id']) for p in manage.entries(ROOT)['projects']]
    manage.write_json(OUT/'project-checks-final.json',{'scope':'CONFIG_AND_EVIDENCE_REGISTRATION_ONLY','projects':projects})
    manage.write_json(OUT/'runtime.json',manage.doctor())
    xml=OUT/'behavior-tests.xml'
    tests=proof['counts']
    summary={'recorded_at':datetime.now(timezone.utc).isoformat(),'skill_structure':structural,'broken_local_links':links,
             'behavior_tests':tests,'test_xml_sha256':manage.digest(xml),
             'version_bound_test_evidence':proof,
             'independent_review':independent,
             'scope':'Workbench tests include synthetic practice only. No live competition paper, translation or submission certified.',
             'discovery':manage.discover(ROOT)}
    manage.write_json(OUT/'validation.json',summary)
    manifest_path=ROOT/'skills/skill-stack-manifest.json'
    if links or any(item['exit_code'] for item in structural):
        print(json.dumps({'manifest_updated': False, 'broken_links': len(links), 'skill_structure': structural}, ensure_ascii=False))
        return 1
    old=manage.read_json(manifest_path)
    if not (OUT/'prior-skill-stack-manifest.json').exists():
        manage.write_json(OUT/'prior-skill-stack-manifest.json',old)
    old['updated_at']=datetime.now(timezone.utc).isoformat()
    old['workbench_entry']={'name':'modeling-workbench','path':'skills/modeling-workbench/SKILL.md','files':tree(ROOT/'skills/modeling-workbench')}
    controller=tree(ROOT/'skills/cumcm-champion-workflow')
    old['active_controller']['files']=controller
    old['active_controller']['tree_sha256']=hashlib.sha256(json.dumps(controller,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    old['paper_editor']['files']=tree(ROOT/'skills/modeling-paper-editor')
    old['contest_profiles']['mcm-icm-preparation']['files']=tree(ROOT/'skills/mcm-icm-preparation')
    old['workbench']={'root':'workbench','files':tree(ROOT/'workbench'), 'registry':'workbench/registry.json'}
    old['production_skill_versions'] = {
        name: value for name, value in proof['versions'].items()
        if name.startswith('.agents/skills/math-modeling/')
    }
    old['validation']={'structure':'PASS' if all(s['exit_code']==0 for s in structural) else 'FAIL',
                       'broken_links':len(links),'behavior_tests':tests,
                       'independent_review':independent,
                       'evidence':(OUT/'validation.json').relative_to(ROOT).as_posix(),'scope':summary['scope']}
    manage.write_json(manifest_path,old)
    print(json.dumps({'skill_structure_exit_codes':[s['exit_code'] for s in structural],
                      'broken_links':len(links),'behavior_tests':tests,'discovered_projects':len(summary['discovery']['discovered_roots'])},ensure_ascii=False))
    return 1 if links or any(s['exit_code'] for s in structural) or tests['errors'] or tests['failures'] else 0


if __name__=='__main__':
    sys.exit(main())
