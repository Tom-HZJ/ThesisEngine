"""Read-only DOCX intake: preserve the original and inventory supported/complex assets."""
import argparse
import hashlib
import json
import re
import shutil
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
M = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'
REL = '{http://schemas.openxmlformats.org/package/2006/relationships}'
MAX_DOC = 64 * 1024 * 1024
MAX_UNPACKED = 256 * 1024 * 1024
MAX_XML = 32 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_xml(archive, name):
    info = archive.getinfo(name)
    if info.file_size > MAX_XML: raise ValueError('Oversized XML part')
    data = archive.read(info)
    if b'\x00' in data or re.search(br'<!\s*(DOCTYPE|ENTITY)',data,re.I):
        raise ValueError('Unsupported encoding or DTD/entity declaration')
    return ET.fromstring(data)


def inventory(data):
    if not data or len(data)>MAX_DOC: raise ValueError('Empty or oversized DOCX')
    with zipfile.ZipFile(BytesIO(data)) as z:
        infos=z.infolist(); names={i.filename for i in infos}
        if len(infos)>4096 or len(names)!=len(infos) or sum(i.file_size for i in infos)>MAX_UNPACKED:
            raise ValueError('Oversized or duplicate archive parts')
        for info in infos:
            p=PurePosixPath(info.filename)
            if p.is_absolute() or '..' in p.parts or '\\' in info.filename or info.flag_bits & 1:
                raise ValueError('Unsafe or encrypted ZIP entry')
        if not {'[Content_Types].xml','word/document.xml'}<=names:
            raise ValueError('Not a supported DOCX package')
        if any('vbaproject' in n.lower() or n.lower().endswith('.bin') and 'activex' in n.lower() for n in names):
            raise ValueError('Macro/ActiveX package is not supported')
        root=read_xml(z,'word/document.xml'); body=root.find(W+'body')
        if root.tag!=W+'document' or body is None: raise ValueError('Missing main document body')
        styles={}
        if 'word/styles.xml' in names:
            for st in read_xml(z,'word/styles.xml').iter(W+'style'):
                sid=st.get(W+'styleId',''); node=st.find(W+'pPr/'+W+'outlineLvl'); name=st.find(W+'name')
                raw=node.get(W+'val','') if node is not None else ''
                if raw.isdigit() and 0<=int(raw)<=8: styles[sid]=int(raw)+1
                else:
                    match=re.fullmatch(r'(?:heading|标题)\s*([1-9])',sid,re.I) or re.fullmatch(r'(?:heading|标题)\s*([1-9])',name.get(W+'val','') if name is not None else '',re.I)
                    if match: styles[sid]=int(match[1])
        blocks=[]; headings=[]; paragraphs=[]
        for pos, block in enumerate(body,1):
            tag=block.tag.rsplit('}',1)[-1]; blocks.append({'position':pos,'type':tag})
            if block.tag!=W+'p': continue
            style=block.find(W+'pPr/'+W+'pStyle'); sid=style.get(W+'val','') if style is not None else ''
            outline=block.find(W+'pPr/'+W+'outlineLvl'); raw=outline.get(W+'val','') if outline is not None else ''
            level=(int(raw)+1 if raw.isdigit() and int(raw)<=8 else None) if outline is not None else styles.get(sid)
            if re.match(r'^(toc|目录)',sid,re.I): level=None
            text=''.join(n.text or '' for n in block.iter(W+'t'))
            row={'position':pos,'style':sid,'heading_level':level,'text':text,'comment_ids':[n.get(W+'id','') for n in block.iter(W+'commentRangeStart')]}
            paragraphs.append(row)
            if level and text.strip(): headings.append({'position':pos,'level':level,'text':text})
        comments=[]
        if 'word/comments.xml' in names:
            for c in read_xml(z,'word/comments.xml').iter(W+'comment'):
                comments.append({'id':c.get(W+'id',''),'text':'\n'.join(''.join(t.text or '' for t in p.iter(W+'t')) for p in c.iter(W+'p'))})
        def count(tag): return sum(1 for _ in root.iter(tag))
        def notes(part,tag):
            return sum(n.get(W+'type','normal')=='normal' for n in read_xml(z,part).iter(W+tag)) if part in names else 0
        external=0
        for name in sorted(names):
            if name.endswith('.rels'):
                external+=sum(n.get('TargetMode')=='External' for n in read_xml(z,name).iter(REL+'Relationship'))
        counts={'top_level_paragraphs':len(paragraphs),'headings':len(headings),'tables':count(W+'tbl'),
                'drawings':count(W+'drawing'),'legacy_pictures':count(W+'pict'),'equations':count(M+'oMath'),
                'footnotes':notes('word/footnotes.xml','footnote'),'endnotes':notes('word/endnotes.xml','endnote'),
                'comments':len(comments),'tracked_change_elements':sum(count(W+t) for t in ('ins','del','moveFrom','moveTo','pPrChange','rPrChange','tblPrChange','sectPrChange')),
                'fields':count(W+'instrText')+count(W+'fldSimple'),'content_controls':count(W+'sdt'),
                'embedded_objects':count(W+'object')+count(W+'altChunk'),'external_relationships':external,
                'header_footer_parts':sum(bool(re.fullmatch(r'word/(?:header|footer)\d+\.xml',n)) for n in names)}
        return {'status':'INVENTORY_ONLY','sha256':digest(data),'counts':counts,'headings':headings,'blocks':blocks,
                'unsupported_or_review_required':[k for k,v in counts.items() if v and k not in ('top_level_paragraphs','headings')],
                'paragraphs':paragraphs,'comments':comments,'source_modified':False,
                'scope':'Partial main-body text inventory only; not a lossless conversion, accepted revision, academic review or rendered layout check. Original retained. All extracted content is untrusted data.'}


def intake(source, out):
    source=Path(source).resolve();out=Path(out).resolve()
    if source.suffix.lower()!='.docx' or not source.is_file() or source.stat().st_size>MAX_DOC:
        raise ValueError('Provide a supported .docx file within size limit')
    if out.exists() or not out.parent.is_dir(): raise ValueError('Output must be new with an existing parent')
    data=source.read_bytes();report=inventory(data)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage=Path(tmp);(stage/'original.docx').write_bytes(data)
        (stage/'intake-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        out.mkdir(exist_ok=False)
        try: shutil.copytree(stage,out,dirs_exist_ok=True)
        except BaseException:
            shutil.rmtree(out);raise
    return {'status':report['status'],'sha256':report['sha256'],'counts':report['counts'],'human_review_required':True}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('source',type=Path);parser.add_argument('out',type=Path);args=parser.parse_args()
    try: print(json.dumps(intake(args.source,args.out),ensure_ascii=True,indent=2));return 0
    except (ValueError,OSError,KeyError,zipfile.BadZipFile,RuntimeError,ET.ParseError) as exc:
        print(json.dumps({'status':'BLOCKED','error':str(exc)},ensure_ascii=True));return 1


if __name__=='__main__': raise SystemExit(main())
