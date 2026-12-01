"""Plain-text thesis builder with native TOC and rendered-page hard checks."""
import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path
import fitz
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.enum.section import WD_SECTION_START
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from engine.evidence import audit, manuscript, inside

DEFAULT={'font':'Noto Serif CJK SC','heading_font':'Noto Sans CJK SC','western_font':'Times New Roman','body_pt':12,'line_pt':20,'top_cm':3,'bottom_cm':2.5,'left_cm':2.6,'right_cm':2.6}
def norm(s):return re.sub(r'\s+','',s)
def roman(n):
    out=''
    for v,s in ((1000,'M'),(900,'CM'),(500,'D'),(400,'CD'),(100,'C'),(90,'XC'),(50,'L'),(40,'XL'),(10,'X'),(9,'IX'),(5,'V'),(4,'IV'),(1,'I')):
        q,n=divmod(n,v);out+=s*q
    return out

def xmlrun(p,tag,kind=None,text=None):
    el=OxmlElement(tag)
    if kind:el.set(qn('w:fldCharType'),kind)
    if text is not None:el.set(qn('xml:space'),'preserve');el.text=' '+text+' '
    p.add_run()._r.append(el)
def field(p,code,cache):
    xmlrun(p,'w:fldChar','begin');xmlrun(p,'w:instrText',text=code);xmlrun(p,'w:fldChar','separate');p.add_run(str(cache));xmlrun(p,'w:fldChar','end')

def build(root, dest, pages):
    root=Path(root).resolve(); cfg=json.loads(inside(root,'context/layout.json').read_text(encoding='utf-8'))
    title=cfg['title']; c=DEFAULT|cfg.get('style',{})
    if not isinstance(title,str) or not title.strip() or '\n' in title:raise ValueError('nonempty single-line title required')
    for k in ('font','heading_font','western_font'):
        if not isinstance(c[k],str) or not c[k].strip():raise ValueError('invalid font')
    for k in ('body_pt','line_pt','top_cm','bottom_cm','left_cm','right_cm'):
        if not isinstance(c[k],(int,float)) or isinstance(c[k],bool) or not (0<c[k]<50):raise ValueError('invalid style: '+k)
    if min(c[k] for k in ('top_cm','bottom_cm','left_cm','right_cm'))<2 or max(c[k] for k in ('top_cm','bottom_cm','left_cm','right_cm'))>5 or c['line_pt']<c['body_pt']*1.2:raise ValueError('unsupported margin/line spacing')
    parts=manuscript(root);heads=[(lv,t) for _,rows in parts for lv,t,_,_ in rows if lv]+[(1,'参考文献')]
    if len({norm(t) for _,t in heads})!=len(heads):raise ValueError('duplicate normalized heading')
    d=Document();s=d.sections[0];s.page_width=Cm(21);s.page_height=Cm(29.7)
    for k in ('top','bottom','left','right'):setattr(s,k+'_margin',Cm(c[k+'_cm']))
    s.footer_distance=Cm(1.2);s.header_distance=Cm(1)
    def style(name,size,bold=False,center=False,indent=0,keep=False):
        st=d.styles[name] if name in d.styles else d.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
        st.font.name=c['western_font'];st.font.size=Pt(size);st.font.bold=bold;st.font.color.rgb=RGBColor(0,0,0)
        fonts=st.element.get_or_add_rPr().rFonts;fonts.set(qn('w:eastAsia'),c['heading_font'] if bold else c['font'])
        for k in ('asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme'):fonts.attrib.pop(qn('w:'+k),None)
        p=st.paragraph_format;p.first_line_indent=Pt(indent);p.left_indent=Pt(0);p.right_indent=Pt(0);p.line_spacing=Pt(max(c['line_pt'],size*1.4));p.space_before=Pt(8 if keep else 0);p.space_after=Pt(5 if keep else 0);p.alignment=WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT;p.keep_with_next=keep;p.keep_together=keep;p.page_break_before=False;p.widow_control=True
        return st
    style('Normal',c['body_pt'],indent=2*c['body_pt']);d.styles['Normal'].paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
    style('FrontTitle',16,True,True,keep=True);style('Footer',10,center=True)
    for i in range(1,4):
        style('Heading '+str(i),17-i,True,i==1,keep=True)
        st=style('TOC '+str(i),c['body_pt'],i==1);st.paragraph_format.left_indent=Pt(12*(i-1));st.paragraph_format.keep_together=True
        st.paragraph_format.tab_stops.add_tab_stop(Cm(21-c['left_cm']-c['right_cm']),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
    def section(fmt,start=None):
        sec=d.add_section(WD_SECTION_START.NEW_PAGE);pr=sec._sectPr
        old=pr.find(qn('w:pgNumType'))
        if old is not None:pr.remove(old)
        e=OxmlElement('w:pgNumType');e.set(qn('w:fmt'),fmt)
        if start is not None:e.set(qn('w:start'),str(start))
        pr.insert_element_before(e,'w:cols','w:formProt','w:vAlign','w:noEndnote','w:titlePg','w:textDirection','w:bidi','w:rtlGutter','w:docGrid','w:sectPrChange')
        sec.footer.is_linked_to_previous=False;p=sec.footer.paragraphs[0];p.clear();p.style=d.styles['Footer'];field(p,'PAGE','1')
    d.add_paragraph(title,'FrontTitle');d.add_paragraph('科研写作样稿 / Research draft','FrontTitle')
    for i,front in enumerate(('摘要','ABSTRACT')):
        section('upperRoman',1 if i==0 else None);d.add_paragraph(front,'FrontTitle')
        for _,t,_,_ in parts[i][1]:d.add_paragraph(t)
    section('upperRoman');d.add_paragraph('目录','FrontTitle')
    for ix,(lv,t) in enumerate(heads,1):
        p=d.add_paragraph(style='TOC '+str(lv))
        if ix==1:
            xmlrun(p,'w:fldChar','begin');xmlrun(p,'w:instrText',text=r'TOC \o "1-3" \h \z');xmlrun(p,'w:fldChar','separate')
        p.add_run(t+'\t');field(p,f'PAGEREF TEHeading{ix:04}',pages.get(t,1))
        if ix==len(heads):xmlrun(p,'w:fldChar','end')
    ix=0
    def heading(lv,t):
        nonlocal ix
        ix+=1;p=d.add_heading(t,lv);a=OxmlElement('w:bookmarkStart');a.set(qn('w:id'),str(ix));a.set(qn('w:name'),f'TEHeading{ix:04}');b=OxmlElement('w:bookmarkEnd');b.set(qn('w:id'),str(ix));p._p.insert(1,a);p._p.append(b)
    for j,(_,rows) in enumerate(parts[2:]):
        section('decimal',1 if j==0 else None)
        for lv,t,_,_ in rows:
            if lv:heading(lv,t)
            else:d.add_paragraph(t)
    section('decimal');heading(1,'参考文献')
    for line in inside(root,'literature/references.txt').read_text(encoding='utf-8').splitlines():
        if line.strip():d.add_paragraph(line)
    d.core_properties.title=title;d.core_properties.author='';d.save(dest)
    return heads

def inspect(pdf,heads,strict=True):
    with fitz.open(pdf) as doc:
        lines=[];foot=[];bookmarks=doc.get_toc()
        for p in doc:
            # Supported profile has >=2 cm margins and a 1.2 cm footer distance.
            cut=p.rect.height-54
            lines.append([s.strip() for s in p.get_text(clip=fitz.Rect(0,0,p.rect.width,cut)).splitlines() if s.strip()]);foot.append(p.get_text(clip=fitz.Rect(0,cut,p.rect.width,p.rect.height)).strip())
    start=[i for i,(ls,f) in enumerate(zip(lines,foot)) if ls and norm(ls[0])==norm(heads[0][1]) and f=='1']
    if len(start)!=1:raise ValueError('cannot locate first body page')
    start=start[0];pages={};physical={};cursor=start
    for lv,t in heads:
        hits=[i for i in range(cursor,len(lines)) if norm(t) in [norm(x) for x in lines[i]]]
        if not hits:raise ValueError('heading missing or wrapped: '+t)
        i=hits[0];cursor=i;physical[t]=i;pages[t]=int(foot[i])
    if not strict:return pages
    def front_position(title):
        hits=[i for i,ls in enumerate(lines[:start]) if ls and ls[0]==title]
        return hits[0] if len(hits)==1 else -1
    zh,en,toc_start=[front_position(t) for t in ('摘要','ABSTRACT','目录')]
    toc=[];bad=[]
    for ls in lines[max(toc_start,0):start]:
        for line in ls:
            if line=='目录':continue
            m=re.fullmatch(r'(.+?)\.{2,}\s*(\d+)',line)
            if m:toc.append((norm(m[1]),int(m[2])))
            else:bad.append(line)
    main=[t for lv,t in heads if lv==1]
    checks={'cover_no_number':foot[0]=='','front_pages':zh==1 and zh<en<toc_start<start,'front_roman':foot[1:start]==[roman(i) for i in range(1,start)],'body_numbering':foot[start:]==[str(i) for i in range(1,len(lines)-start+1)],'nonblank':all(lines),'single_toc_title':sum(x=='目录' for ls in lines for x in ls)==1,'no_toc_continued':not any(re.search(r'目录[（(]?续',norm(x)) for ls in lines for x in ls),'chapter_new_page':len({physical[t] for t in main})==len(main) and all(norm(lines[physical[t]][0])==norm(t) for t in main),'bookmark_exact':[(lv,norm(t),p) for lv,t,p in bookmarks]==[(lv,norm(t),physical[t]+1) for lv,t in heads],'toc_exact':toc_start>=0 and not bad and toc==[(norm(t),pages[t]) for _,t in heads],'toc_separate':all(any(re.fullmatch(r'.+?\.{2,}\s*\d+',x) for x in ls) for ls in lines[max(toc_start,0):start]) and all(not re.fullmatch(r'.+?\.{2,}\s*\d+',x) for ls in lines[start:] for x in ls)}
    return {'passed':all(checks.values()),'checks':checks,'pages':len(lines),'toc_entries':len(toc),'toc_pages':start-toc_start if toc_start>=0 else 0,'body_start':start+1,'heading_pages':pages,'scope':'PDF structural checks; visual review and Word/WPS verification separate.'}

def deliver(root,output):
    root=Path(root).resolve();output=Path(output).resolve()
    result=audit(root)
    if not result['passed']:raise ValueError(json.dumps(result,ensure_ascii=False))
    exe=shutil.which('libreoffice') or shutil.which('soffice')
    if not exe:raise RuntimeError('LibreOffice not found; no layout pass')
    if output.exists() or not output.parent.is_dir():raise ValueError('output must be a new directory with existing parent')
    with tempfile.TemporaryDirectory(dir=output.parent) as td:
        temp=Path(td);docx=temp/'thesis.docx';pdf=temp/'thesis.pdf';pages={}
        for attempt in range(4):
            heads=build(root,docx,pages);pdf.unlink(missing_ok=True)
            subprocess.run([exe,'-env:UserInstallation='+(temp/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',str(temp),str(docx)],check=True,timeout=120,capture_output=True)
            if not pdf.is_file():raise RuntimeError('PDF render failed')
            actual=inspect(pdf,heads,False)
            if actual==pages:
                report=inspect(pdf,heads);report['renders']=attempt+1
                if not report['passed']:raise ValueError(json.dumps(report,ensure_ascii=False))
                output.mkdir(exist_ok=False)
                for path in (docx,pdf):shutil.copy2(path,output/path.name)
                for name,data in [('layout.json',report),('evidence.json',result)]: (output/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
                return report
            pages=actual
    raise RuntimeError('pagination did not converge')

if __name__=='__main__':print(json.dumps(deliver(sys.argv[1],sys.argv[2]),ensure_ascii=False,indent=2))
