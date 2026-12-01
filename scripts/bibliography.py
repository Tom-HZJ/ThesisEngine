"""Render a numbered bibliography preview with pinned public CSL styles and local Pandoc.

No manuscript content is sent to a server. Formatting is not metadata or citation approval.
"""
import argparse
import copy
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path
from urllib.request import Request, build_opener

from scripts.literature import NoRedirect, doi_key

REVISION = '92058423c6cc23b030b5de741ac89a3a90194225'
STYLES = {'2025': 'c80760bad63954ab958b8ebcc1bad218de30f03e',
          '2015': 'cc05707d5feaa7cb78df27a8da7f44de6aeb4934'}
ALLOWED = {'article-journal', 'book', 'chapter', 'paper-conference', 'thesis', 'report',
           'standard', 'webpage', 'dataset', 'article'}
IDENT = re.compile(r'[A-Za-z][A-Za-z0-9_-]{0,63}\Z')
MARK = re.compile(r'\s*\[\[claim:[A-Za-z0-9_-]+\]\]\s*$')
CITATION = re.compile(r'\[(\d+)\]')
GROUP = re.compile(r'\[\d+(?:\s*[,，;；–—-]\s*\d+)+\]')


def blob_sha(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode('ascii')+b'\0'+data).hexdigest()


def style_bytes(standard, local=None):
    if standard not in STYLES:
        raise ValueError('Select the school-required standard: 2015 or 2025')
    filename = f'china-national-standard-gb-t-7714-{standard}-numeric.csl'
    url = f'https://raw.githubusercontent.com/citation-style-language/styles/{REVISION}/{filename}'
    if local is None:
        request = Request(url, headers={'User-Agent': 'ThesisEngine bibliography style fetch'})
        with build_opener(NoRedirect()).open(request, timeout=20) as response:
            data = response.read(1_000_001)
    else:
        data = Path(local).read_bytes()
    if len(data) > 1_000_000 or blob_sha(data) != STYLES[standard]:
        raise ValueError('CSL style does not match the pinned upstream file')
    return data, {'standard': standard, 'revision': REVISION, 'git_blob_sha1': STYLES[standard],
                  'sha256': hashlib.sha256(data).hexdigest(), 'url': url,
                  'license': 'CC-BY-SA-3.0', 'style_is_unmodified': True}


def nonempty(value):
    return isinstance(value, str) and bool(value.strip()) and '\n' not in value and '\r' not in value


def date_parts(value):
    if not isinstance(value, dict) or not isinstance(value.get('date-parts'), list) or len(value['date-parts']) != 1:
        raise ValueError('CSL date requires one date-parts array')
    parts = value['date-parts'][0]
    if not isinstance(parts, list) or not 1 <= len(parts) <= 3 or any(type(x) is not int for x in parts):
        raise ValueError('Invalid CSL date-parts')
    date(*([*parts, *([1]*(3-len(parts)))]))
    return parts


def validate(records):
    if not isinstance(records, list) or not 1 <= len(records) <= 500:
        raise ValueError('Expected 1-500 CSL JSON records in confirmed numeric order')
    output, ids, dois = [], set(), set()
    required = {'article-journal': ('container-title',),
                'book': ('publisher', 'publisher-place'),
                'chapter': ('container-title', 'publisher', 'publisher-place', 'page'),
                'paper-conference': ('container-title', 'publisher', 'publisher-place', 'page'),
                'thesis': ('publisher', 'publisher-place'),
                'report': ('publisher',),
                'standard': ('number', 'publisher'),
                'webpage': ('URL',),
                'dataset': ('publisher',),
                'article': ('publisher',)}
    for raw in records:
        if not isinstance(raw, dict):
            raise ValueError('Expected a CSL record object')
        r = copy.deepcopy(raw)
        ident = r.get('id')
        if not isinstance(ident, str) or not IDENT.fullmatch(ident) or ident in ids:
            raise ValueError('Invalid or duplicate stable reference ID')
        ids.add(ident)
        typ = r.get('type')
        if typ not in ALLOWED or not nonempty(r.get('title')):
            raise ValueError(f'{ident}: missing title or unsupported CSL type')
        # Do not guess names from display strings; retain Chinese names/organizations
        # using literal or explicit family/given fields.
        authors = r.get('author')
        if not isinstance(authors, list) or not authors:
            raise ValueError(f'{ident}: author/organization required in this preview subset')
        for a in authors:
            if not isinstance(a, dict) or not (nonempty(a.get('literal')) or nonempty(a.get('family'))):
                raise ValueError(f'{ident}: author requires literal or family')
        date_parts(r.get('issued'))
        for field in required[typ]:
            if not nonempty(r.get(field)):
                raise ValueError(f'{ident}: missing {field}; complete metadata instead of guessing')
        if typ == 'article-journal' and not any(nonempty(r.get(k)) for k in ('page','article-number','URL','DOI')):
            raise ValueError(f'{ident}: journal needs pages, article number or online identifier')
        if typ in ('webpage','dataset','article'):
            if not (nonempty(r.get('URL')) or nonempty(r.get('DOI'))):
                raise ValueError(f'{ident}: online resource needs URL or DOI')
            if len(date_parts(r.get('accessed'))) != 3:
                raise ValueError(f'{ident}: accessed date needs year, month, day')
        if 'DOI' in r:
            doi = doi_key(r['DOI'])
            if doi in dois:
                raise ValueError('Duplicate DOI; reconcile the records before numbering')
            dois.add(doi)
            r['DOI'] = doi
        # Limit output fields and prevent CSL processor from dereferencing unrelated
        # user-provided metadata or serializing unnecessary private fields.
        keep = {'id','type','title','author','editor','translator','issued','accessed',
                'publisher','publisher-place','container-title','collection-title','volume',
                'issue','page','article-number','edition','number','genre','version',
                'language','DOI','URL','ISBN','ISSN','event-title','event-place'}
        output.append({k:v for k,v in r.items() if k in keep})
    return output


def run_pandoc(exe, args, text):
    cp = subprocess.run([exe, *args], input=text.encode('utf-8'), stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE, timeout=60, check=True)
    return cp.stdout.decode('utf-8'), cp.stderr.decode('utf-8', errors='replace')


def render(records, csl, exe=None):
    records = validate(records)
    exe = exe or shutil.which('pandoc')
    if not exe:
        raise ValueError('Pandoc with citeproc is required (optional for thesis projects)')
    with tempfile.TemporaryDirectory(prefix='thesis-bib-') as t:
        t = Path(t)
        refs, style = t/'refs.json', t/'style.csl'
        refs.write_text(json.dumps(records, ensure_ascii=False), encoding='utf-8')
        style.write_bytes(csl)
        # One citation per paragraph in the already confirmed reference order.
        markdown = '\n\n'.join('[@'+r['id']+']' for r in records)+'\n'
        raw, warning = run_pandoc(exe, ['-f','markdown','-t','json','--citeproc',
                                           '--bibliography='+str(refs),'--csl='+str(style)], markdown)
        ast = json.loads(raw)
        divs = [b for b in ast['blocks'] if b.get('t') == 'Div' and b['c'][0][0] == 'refs']
        if len(divs) != 1:
            raise ValueError('Could not locate unique bibliography in Pandoc output')
        entries = divs[0]['c'][1]
        expected = ['ref-'+r['id'] for r in records]
        if [b['c'][0][0] for b in entries if b.get('t') == 'Div'] != expected or len(entries) != len(expected):
            raise ValueError('CSL result changed reference order or dropped records')
        # Render only the bibliography; no Markdown markers or placeholder text.
        ast['blocks'] = divs
        plain, warning2 = run_pandoc(exe, ['-f','json','-t','plain','--wrap=none'], json.dumps(ast,ensure_ascii=False))
        lines = [s.strip() for s in plain.splitlines() if s.strip()]
        if len(lines) != len(records) or any(not re.match(r'^\['+str(i)+r'\]\s+\S',s) for i,s in enumerate(lines,1)):
            raise ValueError('Unexpected bibliography numbering or multiline entries; review processor output')
        return lines, (warning+warning2).strip()


def citation_order(project, count):
    root = Path(project).resolve()
    paths = [root/'context/abstract_zh.md', root/'context/abstract_en.md']
    paths += sorted(p for p in (root/'chapters').glob('*.md') if p.name != 'README.md')
    if not (root/'chapters').is_dir() or not any(p.is_file() for p in paths[2:]):
        raise ValueError('No thesis chapter files')
    order, missing, unsupported = [], [], []
    for path in paths:
        if not path.is_file():
            continue
        if not path.resolve().is_relative_to(root):
            raise ValueError('Unsafe manuscript path')
        for lineno, line in enumerate(path.read_text(encoding='utf-8').splitlines(),1):
            if line.lstrip().startswith('#'):
                continue
            line = MARK.sub('',line)
            if GROUP.search(line):
                unsupported.append(f'{path.relative_to(root).as_posix()}:{lineno}')
            for value in CITATION.findall(line):
                n = int(value)
                if n < 1 or n > count or value != str(n):
                    missing.append({'number':n,'file':path.relative_to(root).as_posix(),'line':lineno})
                if n not in order:
                    order.append(n)
    unused = sorted(set(range(1,count+1))-set(order))
    return {'first_appearance':order,'undefined':missing,'unused':unused,
            'unsupported_groups':unsupported,'order_matches':order == list(range(1,count+1)),
            'passed':not missing and not unsupported and not unused and order == list(range(1,count+1)),
            'scope':'Numeric [n] tokens only; no automatic renumbering or semantic approval.'}


def preview(records_path, destination, standard, local_style=None, project=None):
    destination = Path(destination)
    if destination.exists() or not destination.parent.is_dir():
        raise ValueError('Output must be a new directory with an existing parent')
    records = validate(json.loads(Path(records_path).read_text(encoding='utf-8')))
    csl, style_info = style_bytes(standard, local_style)
    lines, warnings = render(records, csl)
    order = citation_order(project,len(records)) if project else None
    report = {'style':style_info,'records':len(records),'mapping':[{'number':i,'id':r['id'],'entry':line}
               for i,(r,line) in enumerate(zip(records,lines),1)],
               'citation_order':order,'processor_warnings':warnings,'preview_only':True,
               'metadata_verified':False,'semantic_support_verified':False,'requires_author_review':True}
    destination.mkdir(exist_ok=False)
    try:
        (destination/'references.preview.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
        (destination/'bibliography-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    except BaseException:
        shutil.rmtree(destination)
        raise
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('records',type=Path); p.add_argument('output',type=Path)
    p.add_argument('--standard',choices=tuple(STYLES),required=True)
    p.add_argument('--style-file',type=Path)
    p.add_argument('--project',type=Path)
    args=p.parse_args()
    try:
        r=preview(args.records,args.output,args.standard,args.style_file,args.project)
        print(json.dumps(r,ensure_ascii=True,indent=2))
        return 0 if r['citation_order'] is None or r['citation_order']['passed'] else 1
    except (OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError) as exc:
        print(json.dumps({'error':str(exc),'preview_only':True},ensure_ascii=True))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
