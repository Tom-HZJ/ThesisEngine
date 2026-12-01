import csv, hashlib, json, tempfile, unittest, shutil, importlib.util
from pathlib import Path
from engine.evidence import FIELDS, audit, review_fingerprint

def fixture(root, sections=1):
    for sub in ('context','chapters','literature','data/simulated'): (root/sub).mkdir(parents=True,exist_ok=True)
    source=root/'data/simulated/input.txt';source.write_text('SYNTHETIC fixture only\n',encoding='utf-8')
    (root/'context/layout.json').write_text(json.dumps({'title':'科研写作流程验证样稿'},ensure_ascii=False),encoding='utf-8')
    (root/'literature/references.txt').write_text('[1] 本测试人工构造输入（非正式文献）\n',encoding='utf-8')
    records=[]
    def claim(file,id,text):
        row=dict(zip(FIELDS,[id,file,'data/simulated/input.txt','line 1','APPROVED','fixture only',text,'no scientific conclusion','SYNTHETIC','fixture reviewer','',hashlib.sha256(source.read_bytes()).hexdigest()]))
        row['reviewed_sha256']=review_fingerprint(row);records.append(row)
        return text+' [[C:'+id+']]\n'
    for f,c,t in [('context/abstract_zh.md','zh','本文件仅为模拟流程测试。'),('context/abstract_en.md','en','Synthetic fixture for layout verification only.')]: (root/f).write_text(claim(f,c,t),encoding='utf-8')
    for j in range(1,4):
        f=f'chapters/{j:02}.md';s=f'# 第{j}章 流程验证\n'+claim(f,f'c{j}','本段模拟内容仅用于分页验证。[1]')
        for k in range(1,sections+1):s+=f'## {j}.{k} 验证小节\n'+claim(f,f'c{j}_{k}','此处为模拟段落，用于检查目录条目与正文页码是否一致。')
        (root/f).write_text(s,encoding='utf-8')
    with (root/'literature/evidence.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(records)
    return records

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);self.rows=fixture(self.root)
    def tearDown(self):self.t.cleanup()
    def save(self):
        with (self.root/'literature/evidence.csv').open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(self.rows)
    def check_bad(self,message):
        r=audit(self.root);self.assertFalse(r['passed'],r);self.assertIn(message,' '.join(r['errors']))
    def test_valid(self):self.assertTrue(audit(self.root)['passed'])
    def test_empty(self):
        for p in (self.root/'chapters').glob('*.md'):p.unlink()
        self.check_bad('no chapters')
    def test_unreviewed(self):self.rows[0]['status']='PENDING';self.save();self.check_bad('review not approved')
    def test_changed_text(self):
        p=self.root/'chapters/01.md';p.write_text(p.read_text(encoding='utf-8').replace('模拟内容','真实结果'),encoding='utf-8');self.check_bad('reviewed claim text changed')
    def test_missing_source(self): (self.root/'data/simulated/input.txt').unlink();self.check_bad('invalid local source')
    def test_changed_source(self): (self.root/'data/simulated/input.txt').write_text('changed',encoding='utf-8');self.check_bad('source hash mismatch')
    def test_escape_source(self):self.rows[0]['source']='../outside.txt';self.save();self.check_bad('invalid local source')
    def test_duplicate(self):self.rows.append(self.rows[0]);self.save();self.check_bad('duplicate claim ID')
    def test_missing_evidence(self):self.rows.pop(0);self.save();self.check_bad('missing evidence')
    def test_unsupported_status(self):self.rows[0]['kind']='BLOCKED';self.save();self.check_bad('uncompleted evidence type')
    def test_simulation_label(self):
        p=self.root/'context/abstract_zh.md';s='本文件为真实实验。';p.write_text(s+' [[C:zh]]\n',encoding='utf-8');self.rows[0]['allowed_claim']=s;self.rows[0]['reviewed_sha256']=review_fingerprint(self.rows[0]);self.save();self.check_bad('simulation label missing')
    def test_changed_scope(self):self.rows[0]['scope']='universal';self.save();self.check_bad('review record changed')
    def test_simulation_reclassified(self):
        self.rows[0]['kind']='MEASURED';self.rows[0]['reviewed_sha256']=review_fingerprint(self.rows[0]);self.save();self.check_bad('simulation source/kind mismatch')
    def test_undefined_reference(self):
        p=self.root/'chapters/01.md';p.write_text(p.read_text(encoding='utf-8').replace('[1]','[9]'),encoding='utf-8');self.check_bad('undefined reference')
    def test_unregistered_prose(self):
        p=self.root/'chapters/01.md';p.write_text(p.read_text(encoding='utf-8')+'未登记结论。\n',encoding='utf-8');self.check_bad('expected one prose line')

@unittest.skipUnless((shutil.which('libreoffice') or shutil.which('soffice')) and importlib.util.find_spec('docx') and importlib.util.find_spec('fitz'),'requires render dependencies')
class LayoutTests(unittest.TestCase):
    def test_multi_page_toc(self):
        from engine.layout import deliver, inspect, build
        import fitz
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'project';fixture(root,sections=17);out=Path(t)/'out';r=deliver(root,out)
            self.assertTrue(r['passed']);self.assertGreaterEqual(r['toc_pages'],2);self.assertEqual(r['toc_entries'],55)
            self.assertTrue((out/'thesis.docx').is_file());self.assertTrue((out/'thesis.pdf').is_file())
            with self.assertRaises(ValueError):deliver(root,out)
            heads=build(root,Path(t)/'unused.docx',{})
            # Deliberate post-render corruption: stale page number and forbidden continuation title.
            with fitz.open(out/'thesis.pdf') as doc:
                page=doc[3]; line=next(x for x in page.get_text('dict')['blocks'] if 'lines' in x and any('1.1' in ''.join(y['text'] for y in l['spans']) for l in x['lines']))
                item=next(l for l in line['lines'] if '1.1' in ''.join(y['text'] for y in l['spans']))
                box=fitz.Rect(item['bbox']);page.add_redact_annot(box,fill=(1,1,1));page.apply_redactions();page.insert_text((box.x0,box.y1-2),'1.1 Wrong................99',fontsize=10)
                bad=Path(t)/'wrong.pdf';doc.save(bad)
            self.assertFalse(inspect(bad,heads)['checks']['toc_exact'])
            with fitz.open(out/'thesis.pdf') as doc:
                doc[4].insert_text((85,55),'目录续',fontname='china-s',fontsize=12);bad=Path(t)/'continued.pdf';doc.save(bad)
            self.assertFalse(inspect(bad,heads)['checks']['no_toc_continued'])
            with fitz.open(out/'thesis.pdf') as doc:
                # Insert body chapter heading on same page as the first chapter.
                doc[6].insert_text((85,55),'第2章 流程验证',fontname='china-s',fontsize=12);bad=Path(t)/'chapter.pdf';doc.save(bad)
            self.assertFalse(inspect(bad,heads)['checks']['chapter_new_page'])

if __name__=='__main__':unittest.main()
