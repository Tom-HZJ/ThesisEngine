"""Build a plain-text thesis draft, render it, and fail closed on layout errors."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from scripts.quality_gate import evidence, layout, norm, safe_file
from scripts.doctor import find_renderer

DEFAULT = {'font': 'Noto Serif CJK SC', 'heading_font': 'Noto Sans CJK SC',
           'western_font': 'Times New Roman', 'body_pt': 12, 'line_pt': 20,
           'top_cm': 3, 'bottom_cm': 2.5, 'left_cm': 2.6, 'right_cm': 2.6}
MARK = re.compile(r'(.+?)\s*\[\[claim:([A-Za-z0-9_-]+)\]\]\s*$')
HEAD = re.compile(r'^(#{1,3}) (\S.*)$')


def read_project(root):
    root = Path(root).resolve()
    def read(name):
        return safe_file(root, name).read_text(encoding='utf-8')
    ledger_text = read('literature/evidence.json')
    ledger = json.loads(ledger_text)
    gate = evidence(root, ledger, strict=True)
    if not gate['passed']:
        raise ValueError('Evidence gate: ' + json.dumps(gate, ensure_ascii=False))
    cfg = json.loads(read('context/document.json'))
    profile = json.loads(read('context/layout-profile.json'))
    title = cfg.get('title', '')
    if not isinstance(title, str) or not title.strip() or '\n' in title or '\r' in title:
        raise ValueError('Nonempty single-line document title required')
    style = DEFAULT | cfg.get('style', {})
    if set(style) != set(DEFAULT):
        raise ValueError('Unknown style setting')
    for k in ('font', 'heading_font', 'western_font'):
        if not isinstance(style[k], str) or not style[k].strip():
            raise ValueError('Invalid font')
    for k in ('top_cm','bottom_cm','left_cm','right_cm'):
        if type(style[k]) not in (int,float) or not 2.5 <= style[k] <= 5:
            raise ValueError('Margins supported: 2.5-5 cm')
    if type(style['body_pt']) not in (int,float) or type(style['line_pt']) not in (int,float) or not (10 <= style['body_pt'] <= 14 and 1.2*style['body_pt'] <= style['line_pt'] <= 28):
        raise ValueError('Invalid body font size or line spacing')
    if profile.get('cover_pages') != 1 or profile.get('front_titles') != ['摘要','ABSTRACT'] or profile.get('toc_title') != '目录':
        raise ValueError('Builder supports the V2.1 front-matter convention only')
    # Clip only the empty margin bands; never choose expected headings from the output PDF.
    for field, margin in [('header_pt','top_cm'),('footer_pt','bottom_cm')]:
        band = profile.get(field)
        if type(band) not in (int,float) or not 48 <= band <= style[margin]*72/2.54-1:
            raise ValueError('Profile text extraction bands conflict with page margins')
    refs = {}
    for line in read('literature/references.txt').splitlines():
        if not line.strip():
            continue
        m = re.fullmatch(r'\[(\d+)\]\s+(.+)', line.strip())
        if not m or int(m[1]) < 1 or int(m[1]) in refs:
            raise ValueError('Invalid or duplicate numbered reference')
        refs[int(m[1])] = line.strip()
    if set(refs) != set(range(1,len(refs)+1)) or not refs:
        raise ValueError('Provide consecutive numbered references starting at 1')
    names = ['context/abstract_zh.md','context/abstract_en.md']
    names += [p.relative_to(root).as_posix() for p in sorted((root/'chapters').glob('*.md')) if p.name!='README.md']
    if len(names) < 3:
        raise ValueError('No chapter files')
    parts, heads, used_refs = [], [], set()
    for ix, name in enumerate(names):
        rows, previous = [], 0
        for line in read(name).splitlines():
            line = line.strip()
            if not line:
                continue
            h = HEAD.fullmatch(line)
            if h and ix >= 2:
                level, text = len(h[1]), h[2]
                if level > previous+1 or text in ('目录','摘要','ABSTRACT','参考文献'):
                    raise ValueError('Invalid heading sequence or reserved heading: '+text)
                heads.append({'text':text,'level':level})
                rows.append((level,text)); previous=level
                continue
            m = MARK.fullmatch(line)
            if not m or line.startswith(('#','|','```','- ','* ','> ','![')) or '[[' in m[1] or '![' in m[1] or re.search(r'\$[^$]+\$|\[[0-9,，;；\s–—-]+[-–—,，;；][0-9,，;；\s–—-]*\]', m[1]):
                raise ValueError('Unsupported markup or unregistered prose in '+name)
            text = m[1].strip()
            used_refs.update(int(n) for n in re.findall(r'\[(\d+)\]', text))
            rows.append((0,text))
        if not any(lv==0 for lv,_ in rows):
            raise ValueError('Empty prose in '+name)
        if ix >= 2 and (rows[0][0]!=1 or sum(lv==1 for lv,_ in rows)!=1):
            raise ValueError('Each chapter requires exactly one opening H1: '+name)
        parts.append(rows)
    if not used_refs <= refs.keys():
        raise ValueError('Undefined reference number')
    heads.append({'text':'参考文献','level':1})
    if heads != profile.get('headings') or len({norm(h['text']) for h in heads})!=len(heads):
        raise ValueError('Manuscript headings differ from confirmed layout profile')
    return {'title':title,'style':style,'parts':parts,'heads':heads,'references':[refs[n] for n in sorted(refs)],'profile':profile,'evidence':gate,'ledger_sha256':hashlib.sha256(ledger_text.encode('utf-8')).hexdigest()}


def write_docx(model, dest, pages):
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
    from docx.enum.section import WD_SECTION_START
    from docx.enum.style import WD_STYLE_TYPE
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    d=Document(); sec=d.sections[0]; c=model['style']
    sec.page_width=Cm(21); sec.page_height=Cm(29.7)
    for k in ('top','bottom','left','right'): setattr(sec,k+'_margin',Cm(c[k+'_cm']))
    sec.footer_distance=Cm(1.2); sec.header_distance=Cm(1)
    def style(name, size, bold=False, center=False, indent=0, keep=False):
        st=d.styles[name] if name in d.styles else d.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
        st.font.name=c['western_font']; st.font.size=Pt(size); st.font.bold=bold; st.font.color.rgb=RGBColor(0,0,0)
        fonts=st.element.get_or_add_rPr().rFonts; fonts.set(qn('w:eastAsia'),c['heading_font'] if bold else c['font'])
        for k in ('asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme'): fonts.attrib.pop(qn('w:'+k),None)
        p=st.paragraph_format; p.first_line_indent=Pt(indent); p.left_indent=Pt(0); p.right_indent=Pt(0)
        p.line_spacing=Pt(max(c['line_pt'],size*1.4)); p.space_before=Pt(8 if keep else 0); p.space_after=Pt(5 if keep else 0)
        p.alignment=WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
        p.keep_with_next=keep; p.keep_together=keep; p.page_break_before=False; p.widow_control=True
        return st
    style('Normal',c['body_pt'],indent=2*c['body_pt']).paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
    style('FrontTitle',16,True,True,keep=True); style('Footer',10,center=True); style('ReferenceEntry',c['body_pt'])
    for i in range(1,4):
        style('Heading '+str(i),17-i,True,i==1,keep=True)
        st=style('TOC '+str(i),c['body_pt'],i==1); st.paragraph_format.left_indent=Pt(12*(i-1)); st.paragraph_format.keep_together=True
        st.paragraph_format.tab_stops.add_tab_stop(Cm(21-c['left_cm']-c['right_cm']),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
    def xmlrun(p, tag, kind=None, text=None):
        el=OxmlElement(tag)
        if kind: el.set(qn('w:fldCharType'),kind)
        if text is not None: el.set(qn('xml:space'),'preserve'); el.text=' '+text+' '
        p.add_run()._r.append(el)
    def field(p, code, cache):
        xmlrun(p,'w:fldChar','begin'); xmlrun(p,'w:instrText',text=code); xmlrun(p,'w:fldChar','separate'); p.add_run(str(cache)); xmlrun(p,'w:fldChar','end')
    def section(fmt, start=None):
        sec=d.add_section(WD_SECTION_START.NEW_PAGE); pr=sec._sectPr
        old=pr.find(qn('w:pgNumType'))
        if old is not None: pr.remove(old)
        e=OxmlElement('w:pgNumType'); e.set(qn('w:fmt'),fmt)
        if start is not None: e.set(qn('w:start'),str(start))
        pr.insert_element_before(e,'w:cols','w:formProt','w:vAlign','w:noEndnote','w:titlePg','w:textDirection','w:bidi','w:rtlGutter','w:docGrid','w:sectPrChange')
        sec.footer.is_linked_to_previous=False; p=sec.footer.paragraphs[0]; p.clear(); p.style=d.styles['Footer']; field(p,'PAGE','1')
    d.add_paragraph(model['title'],'FrontTitle'); d.add_paragraph('科研写作样稿 / Research draft','FrontTitle')
    for i,front in enumerate(('摘要','ABSTRACT')):
        section('upperRoman',1 if i==0 else None); d.add_paragraph(front,'FrontTitle')
        for _,text in model['parts'][i]: d.add_paragraph(text)
    section('upperRoman'); d.add_paragraph('目录','FrontTitle')
    heads=model['heads']
    for ix,h in enumerate(heads,1):
        t,lv=h['text'],h['level']; p=d.add_paragraph(style='TOC '+str(lv))
        if ix==1:
            xmlrun(p,'w:fldChar','begin'); xmlrun(p,'w:instrText',text=r'TOC \o "1-3" \h \z'); xmlrun(p,'w:fldChar','separate')
        p.add_run(t+'\t'); field(p,f'PAGEREF TEHeading{ix:04}',pages.get(t,1))
        if ix==len(heads): xmlrun(p,'w:fldChar','end')
    ix=0
    def heading(lv,t):
        nonlocal ix
        ix+=1; p=d.add_heading(t,lv); a=OxmlElement('w:bookmarkStart'); a.set(qn('w:id'),str(ix)); a.set(qn('w:name'),f'TEHeading{ix:04}')
        b=OxmlElement('w:bookmarkEnd'); b.set(qn('w:id'),str(ix)); p._p.insert(1,a); p._p.append(b)
    for j,rows in enumerate(model['parts'][2:]):
        section('decimal',1 if j==0 else None)
        for lv,t in rows:
            if lv: heading(lv,t)
            else: d.add_paragraph(t)
    section('decimal'); heading(1,'参考文献')
    for line in model['references']: d.add_paragraph(line,'ReferenceEntry')
    d.core_properties.title=model['title']; d.core_properties.author=''; d.core_properties.last_modified_by=''
    d.save(dest)


def rendered_pages(pdf, model):
    import fitz
    profile=model['profile']; rows=[]
    with fitz.open(pdf) as doc:
        for p in doc:
            clip=fitz.Rect(0,profile['header_pt'],p.rect.width,p.rect.height-profile['footer_pt'])
            rows.append([norm(x) for x in p.get_text(clip=clip).splitlines() if x.strip()])
        bookmarks=doc.get_toc()
    start=[i for i,lines in enumerate(rows) if lines and lines[0]==norm(model['heads'][0]['text'])]
    if len(start)!=1: raise ValueError('Cannot locate unique first body page')
    start=start[0]; result={}; expected=[]
    for h in model['heads']:
        found=[i for i,lines in enumerate(rows[start:],start) for line in lines if line==norm(h['text'])]
        if len(found)!=1: raise ValueError('Heading missing, duplicated or wrapped: '+h['text'])
        result[h['text']]=found[0]-start+1; expected.append((h['level'],norm(h['text']),found[0]+1))
    if [(lv,norm(t),p) for lv,t,p in bookmarks]!=expected:
        raise ValueError('Rendered PDF bookmarks differ from confirmed headings')
    return result


def build(root, output):
    root=Path(root).resolve(); output=Path(output).resolve(); model=read_project(root)
    if output.exists() or not output.parent.is_dir(): raise ValueError('Output must be a new directory with existing parent')
    exe=find_renderer()
    if not exe: raise RuntimeError('LibreOffice/soffice not found; rendering not verified')
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        tmp=Path(tmp); docx=tmp/'thesis.docx'; pdf=tmp/'thesis.pdf'; pages={}
        for attempt in range(4):
            write_docx(model,docx,pages); pdf.unlink(missing_ok=True)
            subprocess.run([exe,'-env:UserInstallation='+(tmp/'lo-profile').as_uri(),'--headless','--convert-to','pdf','--outdir',str(tmp),str(docx)],check=True,timeout=120,capture_output=True)
            if not pdf.is_file(): raise RuntimeError('PDF render failed')
            actual=rendered_pages(pdf,model)
            if actual!=pages:
                pages=actual; continue
            report=layout(pdf,model['profile']); report['renders']=attempt+1
            if not report['passed']: raise ValueError('Layout gate: '+json.dumps(report,ensure_ascii=False))
            if read_project(root)!=model: raise ValueError('Project changed during render; restart review')
            # Publish only a new completed directory; never overwrite earlier drafts.
            package=tmp/'delivery'; package.mkdir()
            for path in (docx,pdf): shutil.copy2(path,package/path.name)
            for name,data in [('layout-report.json',report),('evidence-report.json',model['evidence'])]:
                (package/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            output.mkdir(exist_ok=False)
            try:
                shutil.copytree(package,output,dirs_exist_ok=True)
            except BaseException:
                shutil.rmtree(output); raise
            return report
    raise RuntimeError('Pagination did not converge in four renders')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project',type=Path); parser.add_argument('output',type=Path); args=parser.parse_args()
    try:
        report=build(args.project,args.output)
    except (ValueError,OSError,RuntimeError,ImportError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        print(json.dumps({'passed':False,'error':str(exc)},ensure_ascii=True)); return 1
    print(json.dumps(report,ensure_ascii=True,indent=2)); return 0


if __name__=='__main__':
    raise SystemExit(main())
