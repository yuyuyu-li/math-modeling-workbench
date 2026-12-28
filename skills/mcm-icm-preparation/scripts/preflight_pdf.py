"""Inspect one exported 2027 COMAP PDF. Machine checks never certify compliance."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys

PROFILE = Path(__file__).resolve().parents[3] / 'workbench/profiles/mcm-icm-2027.json'
AI_HEADING = re.compile(r'Report\s+on\s+Use\s+of\s+AI(?:\s+Tools)?', re.I)
HEADER = re.compile(r'(?:(?:Team|Control)(?:\s+Control)?\s*(?:Number|No\.?|#)?\s*:?\s*\d+[, |–-]*)?'
                    r'(?:Page\s*\d+(?:\s*(?:of|/)\s*\d+)?)?', re.I)
SUMMARY = re.compile(r'^(?:(?:20\d{2}\s+)?(?:MCM(?:\s*/\s*ICM)?|ICM)\s+)?Summary(?:\s+Sheet)?:?$', re.I)
PLACEHOLDER = re.compile(r'\b(?:TBD|TODO)\b|<\s*insert\b', re.I)
CONTINUED = re.compile(r'^Summary(?: Sheet)?[\s(,–-]+continued\b', re.I)
REFERENCES = re.compile(r'(?:(?:[\d.]+|[IVX]+\.?)\s+)?(?:References|Bibliography|Works Cited):?', re.I)
APPENDIX = re.compile(r'^Append(?:ix|ices)\b', re.I)


def _body(text):
    """Remove recognizable running headers, never arbitrary lines before a section."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    while lines and HEADER.fullmatch(lines[0]):
        lines.pop(0)
    return lines


def _solution_count(pages, report, start):
    errors = report['errors']
    n = len(pages)
    headings = [i for i, lines in enumerate(pages, 1) if lines and AI_HEADING.fullmatch(lines[0])]
    report['ai_heading_pages'] = headings
    if report['ai_used'] == 'no':
        if start is not None or headings:
            errors.append(f'AI use declared no, but a boundary or report was found (pages {headings}).')
    elif report['ai_used'] != 'yes':
        errors.append('Confirm AI use as yes or no before preflight.')
    elif type(start) is not int or not 2 <= start <= n:
        errors.append(f'Set --ai-report-start to the first AI report page (2..{n}).')
    elif headings != [start]:
        errors.append(f'Page {start}: expected a unique AI report heading immediately after the header. '
                      f'Found candidate pages {headings}. Check the contents page and section breaks.')
    elif not any(pages[start - 1][1:]) and not any(pages[start:]):
        errors.append(f'Page {start}: the AI report has a heading but no disclosure text.')
    else:
        # Never exclude solution sections merely because they follow a claimed AI boundary.
        for i, lines in enumerate(pages[start - 1:], start):
            if any(PLACEHOLDER.search(line) for line in lines):
                errors.append(f'Page {i}: possible placeholder in AI report. Check the original interaction record.')
                return n
            if any(REFERENCES.fullmatch(line) or APPENDIX.match(line) for line in lines):
                errors.append(f'Page {i}: possible references or appendix inside AI report. '
                              'Resolve the section boundary before excluding pages.')
                return n
        return start - 1
    return n


def _sections(pages, report, start, tools):
    errors = report['errors']
    count = _solution_count(pages, report, start)
    report['solution_pages'] = count
    if not count:
        errors.append('PDF has no pages.')
        return
    summary = [i for i, line in enumerate(pages[0]) if SUMMARY.search(line)]
    if not summary:
        errors.append('Page 1: missing Summary Sheet or standalone Summary heading.')
    else:
        following = pages[0][summary[-1] + 1:]
        stop = next((i for i, line in enumerate(following) if REFERENCES.fullmatch(line)), len(following))
        if not any(re.search(r'[A-Za-z]{2}', line) and not PLACEHOLDER.search(line) for line in following[:stop]):
            errors.append('Page 1: no readable summary text below heading. Check extraction and layout.')
    if count >= 2 and pages[1] and CONTINUED.match(pages[1][0]):
        errors.append('Page 2: summary appears to continue beyond the single-page Summary Sheet.')

    solution = [(i, line) for i, lines in enumerate(pages[:count], 1) for line in lines]
    # Use the final standalone heading so a TOC entry cannot hide an empty reference section.
    refs = [j for j, (_, line) in enumerate(solution) if REFERENCES.fullmatch(line)]
    if not refs:
        errors.append(f'Pages 1–{count}: missing recognizable References or Bibliography section. '
                      'Check external sources, citations and text extraction.')
        return
    at = refs[-1]
    ref_page = solution[at][0]
    report['references_page'] = ref_page
    end = next((i for i in range(at + 1, len(solution)) if APPENDIX.match(solution[i][1])), len(solution))
    references = solution[at + 1:end]
    if not any(re.search(r'[A-Za-z]{2}', line) and not PLACEHOLDER.search(line)
               for _, line in references):
        errors.append(f'Page {ref_page}: no readable references following the heading.')
    if report['ai_used'] != 'yes':
        return
    if not tools:
        report['warnings'].append('No --ai-tool names specified. Manually match each tool in text, '
                                  'references and trailing disclosure.')
    elif count < len(pages):
        sections = {
            'solution before references': solution[:at],
            'references': references,
            'AI report': [(i, line) for i, lines in enumerate(pages[count:], count + 1)
                          for line in lines if not AI_HEADING.fullmatch(line)],
        }
        report['ai_tool_pages'] = {}
        for name in tools:
            pattern = re.compile(r'(?<!\w)' + re.escape(name) + r'(?!\w)', re.I)
            found = report['ai_tool_pages'][name] = {}
            for section, lines in sections.items():
                found[section] = sorted({page for page, line in lines if pattern.search(line)})
                if not found[section]:
                    errors.append(f'AI tool {name!r} not found in {section}. Verify model, purpose and citations.')


def _inspect_pages(pdf, control, report, rules, start, tools):
    if pdf.doc.encryption:
        report['errors'].append('Encrypted PDF. Export an unprotected copy for inspection.')
        return
    report['total_pages'] = len(pdf.pages)
    report['metadata'] = {str(k): str(v) for k, v in (pdf.metadata or {}).items()}
    if any(report['metadata'].get(k, '').strip() for k in ('Author', 'Subject')):
        report['warnings'].append('Author/Subject metadata populated. Check identity leaks locally.')
    pages, headers, fonts = [], [], []
    for i, page in enumerate(pdf.pages, 1):
        lines = _body(page.extract_text() or '')
        if not lines:
            report['errors'].append(f'Page {i}: no extractable content beyond headers. '
                                    'Inspect for a blank, scanned page or broken font mapping.')
        pages.append(lines)
        x0, y0, x1, _ = page.bbox
        top = page.crop((x0, y0, x1, y0 + page.height * .15)).extract_text() or ''
        has_control = re.search(r'(?<!\d)' + re.escape(control) + r'(?!\d)', top)
        if not (has_control and re.search(rf'\bPage\s+{i}\b', top, re.I)):
            headers.append(i)
        small = sum(1 for c in page.chars if c.get('text', '').strip()
                    and float(c.get('size', 12)) < rules['minimum_type_pt'] - .1)
        if small:
            fonts.append({'page': i, 'characters_below_11_9pt': small})
    report.update(header_manual_check_pages=headers, small_font_manual_checks=fonts)
    if headers:
        report['warnings'].append(f'Check top control number and page number on pages {headers}.')
    if fonts:
        report['warnings'].append('Sub-12pt characters detected. Inspect body text, scripts and artwork.')
    _sections(pages, report, start, tools)
    limit = rules['max_solution_pages']
    if report['solution_pages'] > limit:
        report['errors'].append(f"Counted {report['solution_pages']} solution pages, limit {limit} "
                                'including summary, references and appendices.')


def inspect_pdf(path, control, ai_used, ai_start=None, *, ai_tools=()):
    """Inspect the bytes hashed below. Keep private reports outside public repositories."""
    path = Path(path)
    errors = []
    report = {
        'scope': 'LIMITED_MACHINE_PREFLIGHT', 'path': str(path.resolve()),
        'control_number': control, 'ai_used': ai_used, 'ai_report_start': ai_start,
        'errors': errors, 'warnings': [], 'machine_checks_pass': False,
        'full_compliance': 'NOT_VERIFIED',
        'manual_review_required': [
            'Recheck current-year official rules and problem-specific requirements.',
            'Inspect every rendered page, English, single-page summary, equations and figures.',
            'Verify anonymity in visible content, metadata, annotations and embedded links.',
            'Verify results, citations, task coverage and truthful complete AI records.',
            'Confirm actual AI boundary and that the trailing report has no extra solution.',
            'Confirm content freeze time, team review and actual platform receipt separately.',
        ],
    }
    if not isinstance(control, str) or not re.fullmatch(r'[0-9]+', control):
        errors.append('Control number must be an ASCII digit string. Preserve leading zeroes.')
        return report
    if path.name != f'{control}.pdf':
        errors.append('Filename must be control-number.pdf (lowercase extension in this check).')
    if (not isinstance(ai_tools, (list, tuple)) or
            any(not isinstance(t, str) or not t.strip() for t in ai_tools) or
            (ai_tools and ai_used != 'yes')):
        errors.append('Specify nonempty --ai-tool names only when --ai-used is yes.')
        return report
    try:
        raw = PROFILE.read_bytes()
        profile = json.loads(raw)
        if (profile['id'], profile['contest'], profile['year']) != ('mcm-icm-2027', 'mcm-icm', 2027):
            raise ValueError('Expected the 2027 COMAP profile.')
        report.update(profile_id=profile['id'], rules_checked_at=profile['checked_at'],
                      profile_sha256=hashlib.sha256(raw).hexdigest())
        rules = profile['solution']
        if not path.is_file():
            errors.append('PDF file missing. Export the actual candidate first.')
            return report
        with path.open('rb') as stream:
            data = stream.read(rules['max_bytes'])
        if len(data) >= rules['max_bytes']:
            report['size_bytes'] = path.stat().st_size
            errors.append(f"Attachment must be smaller than {rules['max_bytes']:,} bytes (decimal MB).")
            return report
        report.update(sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data))
        if not data.startswith(b'%PDF-') or b'%%EOF' not in data[-1024:]:
            errors.append('Missing PDF signature or end marker. Export a complete PDF and retry.')
            return report
        try:
            import pdfplumber
        except ImportError:
            errors.append('PDF reader unavailable. Install pdfplumber with this Python interpreter '
                          'using python -m pip install pdfplumber and retry.')
            return report
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            _inspect_pages(pdf, control, report, rules, ai_start, [t.strip() for t in ai_tools])
    except Exception as exc:
        errors.append(f'Check the 2027 profile and PDF for read errors, encryption or damage. '
                      f'Inspection incomplete ({type(exc).__name__}: {exc}).')
    report['machine_checks_pass'] = not errors
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf', type=Path)
    parser.add_argument('--control-number', required=True)
    parser.add_argument('--ai-used', choices=['yes', 'no'], required=True)
    parser.add_argument('--ai-report-start', type=int, help='First trailing AI report page, one-based.')
    parser.add_argument('--ai-tool', action='append', default=[], help='Match a tool name in all three sections. Repeat per tool.')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    for source in (args.pdf, PROFILE):
        if args.output.resolve() == source.resolve() or (
                args.output.exists() and source.exists() and args.output.samefile(source)):
            parser.error('Output JSON must not overwrite the PDF or rules profile.')
    report = inspect_pdf(args.pdf, args.control_number, args.ai_used, args.ai_report_start, ai_tools=args.ai_tool)
    try:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    except OSError as exc:
        parser.error(f'Cannot save preflight report: {exc}')
    print(json.dumps({'machine_checks_pass': report['machine_checks_pass'],
                      'errors': report['errors'], 'warning_count': len(report['warnings']),
                      'full_compliance': report['full_compliance']}))
    return 0 if report['machine_checks_pass'] else 1


if __name__ == '__main__':
    sys.exit(main())
