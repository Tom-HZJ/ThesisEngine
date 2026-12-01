"""Fail-closed evidence contract. Machine checks are not semantic peer review."""
import csv, hashlib, json, re, sys
from pathlib import Path

FIELDS = 'claim_id chapter source locator status scope allowed_claim prohibited_extension kind reviewer reviewed_sha256 source_sha256'.split()
KINDS = {'PUBLISHED','REFERENCE','MEASURED','COMPUTED','SYNTHETIC'}
MARK = re.compile(r'\s*\[\[C:([A-Za-z0-9_-]+)\]\]\s*$')
HEAD = re.compile(r'^(#{1,3}) (\S.*)$')
REF = re.compile(r'\[(\d+)\]')

def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def review_fingerprint(row):
    return digest(json.dumps({k:row[k] for k in FIELDS if k!='reviewed_sha256'},ensure_ascii=False,sort_keys=True,separators=(',',':')))

def inside(root, name):
    path = (root / name).resolve()
    if not name or Path(name).is_absolute() or not path.is_relative_to(root) or not path.is_file():
        raise ValueError('invalid local source: '+name)
    return path

def manuscript(root):
    root = Path(root).resolve()
    files = [root/'context/abstract_zh.md', root/'context/abstract_en.md']
    chapters = sorted((root/'chapters').glob('[0-9]*.md'))
    if not chapters:
        raise ValueError('no chapters')
    parts = []
    for i, path in enumerate(files+chapters):
        rows = []
        for n,line in enumerate(inside(root,str(path.relative_to(root))).read_text(encoding='utf-8').splitlines(),1):
            line=line.strip()
            if not line: continue
            head=HEAD.fullmatch(line)
            if head and i>=2:
                rows.append((len(head[1]),head[2],None,n)); continue
            mark=MARK.search(line)
            if not mark or line.startswith(('#','|','```','- ','> ','![')):
                raise ValueError(f'{path.name}:{n}: expected one prose line with [[C:id]] or supported heading')
            body=line[:mark.start()].strip()
            if not body or '[[' in body: raise ValueError(f'{path.name}:{n}: malformed claim')
            rows.append((0,body,mark[1],n))
        if not any(r[0]==0 for r in rows): raise ValueError(f'{path.name}: no prose')
        if i>=2 and (rows[0][0]!=1 or sum(r[0]==1 for r in rows)!=1): raise ValueError(f'{path.name}: one H1 at start required')
        previous=0
        for level,_,_,_ in rows:
            if level:
                if level>previous+1: raise ValueError(f'{path.name}: skipped heading level')
                previous=level
        parts.append((str(path.relative_to(root).as_posix()),rows))
    return parts

def audit(root):
    root=Path(root).resolve(); errors=[]; checked=0
    try:
        parts=manuscript(root)
        with inside(root,'literature/evidence.csv').open(encoding='utf-8-sig',newline='') as f:
            reader=csv.DictReader(f)
            if not set(FIELDS)<=set(reader.fieldnames or []): raise ValueError('evidence schema missing fields; migrate to v0.3.1')
            rows=list(reader)
        ledger={}
        for row in rows:
            if any(row.get(k) is None for k in FIELDS) or None in row: raise ValueError('malformed CSV row')
            cid=row['claim_id']
            if not re.fullmatch(r'[A-Za-z0-9_-]+',cid) or cid in ledger: raise ValueError('invalid/duplicate claim ID: '+cid)
            ledger[cid]=row
        refs={}
        for line in inside(root,'literature/references.txt').read_text(encoding='utf-8').splitlines():
            if not line.strip(): continue
            m=re.fullmatch(r'\[(\d+)\]\s+(.+)',line.strip())
            if not m or m[1] in refs: raise ValueError('invalid/duplicate reference entry')
            refs[m[1]]=m[2]
        seen=set(); heads=set()
        for chapter,items in parts:
            for level,body,cid,n in items:
                if level:
                    if body in heads or body in {'目录','参考文献','摘要','ABSTRACT'}: errors.append(f'duplicate/reserved heading: {body}')
                    heads.add(body); continue
                checked+=1; where=f'{chapter}:{n} [{cid}]'
                def need(ok,msg):
                    if not ok: errors.append(f'{where}: {msg}')
                need(cid not in seen,'duplicate use of claim ID');seen.add(cid)
                need(set(REF.findall(body))<=refs.keys(),'undefined reference number')
                row=ledger.get(cid)
                if not row: errors.append(where+': missing evidence');continue
                need(row['chapter']==chapter,'chapter mismatch')
                need(row['status']=='APPROVED' and bool(row['reviewer'].strip()),'review not approved/identified')
                need(row['kind'] in KINDS,'unsupported or uncompleted evidence type')
                need(all(row[k].strip() for k in ('source','locator','scope','allowed_claim','prohibited_extension')),'missing evidence context')
                need(row['allowed_claim']==body,'reviewed claim text changed')
                need(row['reviewed_sha256']==review_fingerprint(row),'review record changed')
                if row['kind']=='SYNTHETIC': need('模拟' in body or 'synthetic' in body.lower(),'simulation label missing')
                try:
                    source=inside(root,row['source'])
                    simulated=(root/'data/simulated').resolve()
                    need((row['kind']=='SYNTHETIC')==source.is_relative_to(simulated),'simulation source/kind mismatch')
                    need(hashlib.sha256(source.read_bytes()).hexdigest()==row['source_sha256'],'source hash mismatch')
                except (OSError,ValueError) as e: errors.append(f'{where}: {e}')
        if seen!=ledger.keys(): errors.append('unused evidence IDs: '+','.join(sorted(ledger.keys()-seen)))
    except (OSError,ValueError,TypeError,csv.Error) as e: errors.append(str(e))
    return {'passed':not errors and checked>0,'checked_claims':checked,'errors':errors,'scope':'Structural evidence contract only; reviewer declarations and semantic support require human verification.'}

if __name__=='__main__':
    report=audit(sys.argv[1]);print(json.dumps(report,ensure_ascii=False,indent=2));sys.exit(0 if report['passed'] else 1)
