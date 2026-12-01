import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from scripts.intake_docx import intake, inventory, digest


class IntakeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.source=self.root/'论文初稿.docx';self.out=self.root/'接管记录'
        d=Document();d.add_heading('第一章 引言',1);p=d.add_paragraph('保留原始段落。');d.add_heading('1.1 研究背景',2)
        d.add_table(rows=1,cols=1).cell(0,0).text='表格数据'
        ins=OxmlElement('w:ins');ins.set(qn('w:id'),'1');p._p.append(ins)
        field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),' PAGE ');p._p.append(field)
        d.save(self.source);self.data=self.source.read_bytes()
    def test_preserve_original(self):
        r=intake(self.source,self.out);self.assertEqual(r['status'],'INVENTORY_ONLY');self.assertEqual(r['sha256'],digest(self.data));self.assertEqual((self.out/'original.docx').read_bytes(),self.data);self.assertEqual(self.source.read_bytes(),self.data)
    def test_structure(self):
        r=inventory(self.data);self.assertEqual(r['counts']['tables'],1);self.assertEqual([h['level'] for h in r['headings']],[1,2]);self.assertIn('tracked_change_elements',r['unsupported_or_review_required']);self.assertIn('fields',r['unsupported_or_review_required']);self.assertIn('保留原始段落。',[p['text'] for p in r['paragraphs']])
    def test_existing_out(self):
        self.out.mkdir();p=self.out/'keep';p.write_text('keep')
        with self.assertRaises(ValueError):intake(self.source,self.out)
        self.assertEqual(p.read_text(),'keep')
    def test_not_docx(self):
        p=self.root/'fake.docx';p.write_text('not a zip')
        with self.assertRaises(zipfile.BadZipFile):intake(p,self.out)
        self.assertFalse(self.out.exists())
    def altered(self,change):
        p=self.root/'altered.docx'
        with zipfile.ZipFile(self.source) as z,zipfile.ZipFile(p,'w') as dest:
            for n in z.namelist(): dest.writestr(n,change(n,z.read(n)))
        return p
    def test_dtd(self):
        p=self.altered(lambda n,b:b'<!DOCTYPE x [<!ENTITY y "test">]>'+b if n=='word/document.xml' else b)
        with self.assertRaisesRegex(ValueError,'DTD'):intake(p,self.out)
    def test_unsafe_zip_path(self):
        with zipfile.ZipFile(self.source,'a') as z:z.writestr('../escape','bad')
        with self.assertRaisesRegex(ValueError,'Unsafe'):intake(self.source,self.out)
    def test_macro_package(self):
        with zipfile.ZipFile(self.source,'a') as z:z.writestr('word/vbaProject.bin','bad')
        with self.assertRaisesRegex(ValueError,'Macro'):intake(self.source,self.out)
    def test_output_not_approved_manuscript(self):
        intake(self.source,self.out);r=json.loads((self.out/'intake-report.json').read_text(encoding='utf-8'));self.assertEqual(r['status'],'INVENTORY_ONLY');self.assertFalse((self.out/'evidence.json').exists());self.assertFalse((self.out/'chapters').exists())
