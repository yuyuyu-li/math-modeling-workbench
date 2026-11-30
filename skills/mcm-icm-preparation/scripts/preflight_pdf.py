"""Limited, read-only COMAP PDF checks. No automatic compliance certification."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import pdfplumber

AI_HEADING = re.compile(r'^Report\s+on\s+Use\s+of\s+AI(?:\s+Tools)?\s*$', re.I)


def inspect_pdf(path, control, ai_used, ai_start=None):
    path = Path(path)
    errors, warnings, manual = [], [], [
        'Recheck current-year official rules and problem-specific requirements.',
        'Inspect every rendered page, English, summary sheet, equations and figures.',
        'Verify anonymity in visible content, metadata, annotations and embedded links.',
        'Verify results, citations, task coverage and truthful complete AI records.',
        'Confirm actual AI boundary and that the trailing report has no extra solution.',
        'Confirm content freeze time, team review and actual platform receipt separately.',
    ]
    report = {'scope':'LIMITED_MACHINE_PREFLIGHT', 'path':str(path.resolve()),
              'control_number':control, 'ai_used':ai_used, 'errors':errors,
              'warnings':warnings,'manual_review_required':manual,
              'full_compliance':'NOT_VERIFIED'}
    if not re.fullmatch(r'\d+', control):
        errors.append('Control number must contain digits only; preserve leading zeroes.')
    if path.name != f'{control}.pdf':
        errors.append('Filename must be control-number.pdf (lowercase PDF extension in this check).')
    if not path.is_file():
        errors.append('PDF file missing.')
        report['machine_checks_pass']=False
        return report
    data=path.read_bytes()
    report.update(sha256=hashlib.sha256(data).hexdigest(),size_bytes=len(data))
    # Conservative decimal MB; avoids accepting a size that depends on MB/MiB interpretation.
    if len(data) >= 25_000_000:
        errors.append('Attachment is not below conservative 25,000,000-byte limit.')
    if ai_used == 'no' and ai_start is not None:
        errors.append('AI boundary supplied while AI use is declared no.')
    try:
        with pdfplumber.open(path) as pdf:
            n=len(pdf.pages)
            report['total_pages']=n
            texts=[p.extract_text() or '' for p in pdf.pages]
            report['metadata']={str(k):str(v) for k,v in (pdf.metadata or {}).items()}
            if n == 0:
                errors.append('PDF has no pages.')
            if any(not t.strip() for t in texts):
                warnings.append('Some pages have no extracted text: scan, blank page or extraction failure; inspect manually.')
            valid_start=ai_start is not None and 2 <= ai_start <= n
            if ai_used == 'yes':
                if not valid_start:
                    errors.append('AI use requires an explicit valid first trailing AI-report page (2..total pages).')
                elif not any(AI_HEADING.fullmatch(line.strip()) for line in texts[ai_start-1].splitlines()[:8]):
                    errors.append('Declared AI boundary does not begin with a recognized standalone report heading near page top.')
            solution_pages=(ai_start-1 if valid_start and ai_used=='yes' else n)
            report['solution_pages']=solution_pages
            if solution_pages > 25:
                errors.append('Main solution exceeds 25 pages, including summary and appendices.')
            if ai_used == 'no' and any(AI_HEADING.fullmatch(line.strip()) for t in texts for line in t.splitlines()[:8]):
                errors.append('AI-report heading found despite AI use being declared no; reconcile the declaration.')
            header_candidates=[]
            font_warnings=[]
            for i,p in enumerate(pdf.pages[:solution_pages],1):
                top=p.crop((0,0,p.width,p.height*.15)).extract_text() or ''
                # The helper reports suspicion only: summary uses official template fields.
                has_control=bool(re.search(r'(?<!\d)'+re.escape(control)+r'(?!\d)',top))
                has_page=bool(re.search(r'\bPage\s+'+str(i)+r'\b',top,re.I))
                if not (has_control and has_page):
                    header_candidates.append(i)
                small=sum(1 for c in p.chars if c.get('text','').strip() and float(c.get('size',12)) < 11.9)
                if small:
                    font_warnings.append({'page':i,'characters_below_11_9pt':small})
            report['header_manual_check_pages']=header_candidates
            report['small_font_manual_checks']=font_warnings
            if header_candidates:
                warnings.append('Possible missing top control/page header; inspect flagged pages and official summary template.')
            if font_warnings:
                warnings.append('Sub-12pt characters detected; inspect body readability vs mathematical scripts/artwork.')
            if any(report['metadata'].get(k,'').strip() for k in ('Author','Subject')):
                warnings.append('Author/Subject metadata populated; inspect for identifying information.')
    except Exception as exc:
        errors.append(f'PDF could not be fully inspected: {type(exc).__name__}: {exc}')
    report['machine_checks_pass']=not errors
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf',type=Path)
    parser.add_argument('--control-number',required=True)
    parser.add_argument('--ai-used',choices=['yes','no'],required=True)
    parser.add_argument('--ai-report-start',type=int)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.resolve()==args.pdf.resolve():
        parser.error('Output JSON must not overwrite the inspected PDF.')
    report=inspect_pdf(args.pdf,args.control_number,args.ai_used,args.ai_report_start)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'machine_checks_pass':report['machine_checks_pass'],
                      'errors':report['errors'],'warning_count':len(report['warnings']),
                      'full_compliance':report['full_compliance']},ensure_ascii=False))
    return 0 if report['machine_checks_pass'] else 1


if __name__=='__main__':
    sys.exit(main())
