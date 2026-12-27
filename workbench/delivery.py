"""Read-only checks on an exported project PDF. Never load code from a project."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from experiments import inside


def inspect_project_pdf(base, conf, tools=()):
    contest = conf['contest']
    if (contest['name'], contest['year'], conf['rules']['profile_id']) != ('mcm-icm', 2027, 'mcm-icm-2027'):
        raise ValueError('pdf-check supports the 2027 MCM/ICM profile only. Verify the target year separately.')
    deliver = conf['deliverables']
    path = inside(base, deliver.get('solution'))
    script = Path(__file__).resolve().parents[1]/'skills/mcm-icm-preparation/scripts/preflight_pdf.py'
    spec = spec_from_file_location('preflight_pdf', script)
    helper = module_from_spec(spec)
    spec.loader.exec_module(helper)
    report = helper.inspect_pdf(path, deliver.get('control_number'), deliver.get('ai_used'),
                                deliver.get('ai_report_start'), ai_tools=tools)
    if conf['languages']['submission'] != 'en' or conf['manuscript']['authoritative_language'] != 'en':
        report['errors'].append('Select English as submission and authoritative manuscript language.')
    if deliver.get('support') or deliver.get('ai_details'):
        report['errors'].append('The COMAP solution must be one PDF with any AI report at the end.')
    report['machine_checks_pass'] = not report['errors']
    report['status'] = 'CHECKS_PASS' if report['machine_checks_pass'] else 'FAIL'
    report['declared_rule_status'] = conf['rules']['status']
    report['scope'] = 'PDF_MACHINE_CHECKS_ONLY'
    return report
