"""Real rendered-document tests; all manuscript content is synthetic."""
import hashlib
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.build_thesis import build, read_project, write_docx
from scripts.quality_gate import evidence, review_fingerprint


def fixture(root, sections=17):
    for folder in ('context','chapters','literature','data/simulated','output'):
        (root/folder).mkdir(parents=True,exist_ok=True)
    source=root/'data/simulated/fixture.txt'; source.write_text('Synthetic fixture only.',encoding='utf-8')
    record={'id':'S1','file':'data/simulated/fixture.txt','sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'kind':'SYNTHETIC','scope':'fixture','locator':'line 1','reference_number':1,'reference_entry':'[1] 合成测试材料，仅用于软件验证，非真实文献。'}
    claims=[]; heads=[]
    def line(name,text):
        cid='C'+str(len(claims)+1); claim={'id':cid,'chapter':name,'text':text,'kind':'SYNTHETIC','scope':'fixture','source':'S1','quote':'Synthetic fixture only.','locator':'line 1','support':'direct','reviewer':'test fixture author','prohibited_extension':'Only a software test, no scientific conclusions.'}
        claim['review_sha256']=review_fingerprint(claim,record); claims.append(claim); return text+' [[claim:'+cid+']]\n'
    for name,text in [('context/abstract_zh.md','【模拟】本文件仅用于版式测试。'),('context/abstract_en.md','【模拟】Synthetic layout test only.')]:
        (root/name).write_text(line(name,text),encoding='utf-8')
    for j in range(1,4):
        name=f'chapters/{j:02}.md'; heading=f'第{j}章 流程验证'; heads.append({'text':heading,'level':1}); body='# '+heading+'\n'+line(name,'【模拟】本段用于分页验证。[1]')
        for k in range(1,sections+1):
            heading=f'{j}.{k} 验证小节'; heads.append({'text':heading,'level':2}); body+='## '+heading+'\n'+line(name,'【模拟】此段用于检查目录条目与正文页码是否一致。')
        (root/name).write_text(body,encoding='utf-8')
    heads.append({'text':'参考文献','level':1})
    profile={'cover_pages':1,'front_titles':['摘要','ABSTRACT'],'toc_title':'目录','header_pt':80,'footer_pt':69,'headings':heads}
    for name,value in [('context/document.json',{'title':'中文论文排版流程测试（模拟）'}),('context/layout-profile.json',profile),('literature/evidence.json',{'sources':[record],'claims':claims})]:
        (root/name).write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8')
    (root/'literature/references.txt').write_text('[1] 合成测试材料，仅用于软件验证，非真实文献。\n',encoding='utf-8')


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name); fixture(self.root,2)
    def edit(self, name, old, new):
        p=self.root/name; p.write_text(p.read_text(encoding='utf-8').replace(old,new),encoding='utf-8')
    def test_valid(self): self.assertEqual(len(read_project(self.root)['heads']),10)
    def test_unmarked_body(self):
        with (self.root/'chapters/01.md').open('a',encoding='utf-8') as f:f.write('未登记事实。\n')
        with self.assertRaisesRegex(ValueError,'unregistered_prose'):read_project(self.root)
    def test_unmarked_abstract(self):
        with (self.root/'context/abstract_zh.md').open('a',encoding='utf-8') as f:f.write('未登记结论。\n')
        with self.assertRaisesRegex(ValueError,'unregistered_prose'):read_project(self.root)
    def test_review_change(self):
        p=self.root/'literature/evidence.json'; d=json.loads(p.read_text(encoding='utf-8')); d['claims'][0]['reviewer']='other'; p.write_text(json.dumps(d),encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'review_fingerprint_mismatch'):read_project(self.root)
    def test_undefined_ref(self):
        self.edit('literature/references.txt','[1]','[2]')
        with self.assertRaises(ValueError):read_project(self.root)
    def test_profile_mismatch(self):
        self.edit('chapters/01.md','第1章 流程验证','第1章 未确认标题')
        with self.assertRaisesRegex(ValueError,'headings differ'):read_project(self.root)
    def test_heading_marker_rejected(self):
        self.edit('chapters/01.md','## 1.1 验证小节','#### 1.1 验证小节')
        with self.assertRaisesRegex(ValueError,'invalid_heading'):read_project(self.root)
    def test_abstract_missing(self):
        (self.root/'context/abstract_en.md').unlink()
        with self.assertRaisesRegex(ValueError,'unsafe_chapter'):read_project(self.root)
    def test_duplicate_chapter_heading(self):
        self.edit('chapters/02.md','第2章 流程验证','第1章 流程验证')
        with self.assertRaisesRegex(ValueError,'headings differ'):read_project(self.root)
    def test_native_fields(self):
        import zipfile
        out=self.root/'draft.docx'; write_docx(read_project(self.root),out,{})
        with zipfile.ZipFile(out) as z:
            xml=z.read('word/document.xml').decode(); self.assertIn('TOC \\o',xml); self.assertIn('PAGEREF TEHeading',xml); self.assertIn('upperRoman',xml); self.assertIn('w:fmt="decimal"',xml)
            self.assertNotIn('[[claim:',xml)


@unittest.skipUnless((shutil.which('libreoffice') or shutil.which('soffice')) and importlib.util.find_spec('fitz') and importlib.util.find_spec('docx'),'LibreOffice and Python render dependencies required')
class RenderTests(unittest.TestCase):
    def test_real_multi_page_toc(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'project'; fixture(root); out=Path(tmp)/'draft'; report=build(root,out)
            self.assertTrue(report['passed'],report); self.assertEqual(report['metrics']['toc_items'],55); self.assertGreaterEqual(report['metrics']['body_physical_page'],6)
            self.assertTrue((out/'thesis.docx').is_file()); self.assertTrue((out/'thesis.pdf').is_file())
            with self.assertRaisesRegex(ValueError,'new directory'):build(root,out)
