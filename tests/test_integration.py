"""Integrated JSON contract, migration boundary, and actual long-layout regression."""
import hashlib
import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.build_thesis import build, read_project
from scripts.demo import make_demo
from scripts.doctor import find_renderer, inspect_environment
from scripts.quality_gate import evidence, review_fingerprint
from test_build_thesis import fixture


class StrictGateTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name); fixture(self.root,2)
        self.path=self.root/'literature/evidence.json'
        self.ledger=json.loads(self.path.read_text(encoding='utf-8'))

    def codes(self):
        report=evidence(self.root,self.ledger,strict=True)
        self.assertFalse(report['passed'],report)
        return {e['code'] for e in report['errors']}

    def test_bibliography_replaced(self):
        (self.root/'literature/references.txt').write_text('[1] 不同来源，人工测试。\n',encoding='utf-8')
        self.assertIn('reference_source_mismatch',self.codes())

    def test_citation_scope_rejected(self):
        row=self.ledger['claims'][2]; row['scope']='another population'
        row['review_sha256']=review_fingerprint(row,self.ledger['sources'][0])
        self.assertIn('scope_mismatch',self.codes())

    def test_unlinked_citation(self):
        source=self.ledger['sources'][0]; source.pop('reference_number')
        for row in self.ledger['claims']:row['review_sha256']=review_fingerprint(row,source)
        self.assertIn('reference_source_mismatch',self.codes())

    def test_planned_claim_not_delivery(self):
        self.ledger['claims'][0]['kind']='PROPOSED'
        self.assertIn('unresolved_claim',self.codes())

    def test_missing_limits(self):
        row=self.ledger['claims'][0]; row.pop('prohibited_extension'); row['review_sha256']=review_fingerprint(row,self.ledger['sources'][0])
        self.assertIn('missing_claim_limits',self.codes())

    def test_invalid_ledger(self):
        self.ledger={'sources':{},'claims':[]}
        self.assertIn('invalid_ledger',self.codes())

    def test_legacy_csv_conflict(self):
        (self.root/'literature/evidence.csv').write_text('old,ledger\n',encoding='utf-8')
        self.assertIn('ambiguous_legacy_ledger',self.codes())

    def test_simulation_outside_simulated_dir(self):
        source=self.ledger['sources'][0]; p=self.root/source['file']; target=self.root/'literature/moved.txt'; p.rename(target); source['file']='literature/moved.txt'
        for row in self.ledger['claims']:row['review_sha256']=review_fingerprint(row,source)
        self.assertIn('simulation_source_location',self.codes())

    def test_abstract_heading_cannot_hide_text(self):
        p=self.root/'context/abstract_zh.md'; p.write_text(p.read_text(encoding='utf-8')+'# 未登记结果\n',encoding='utf-8')
        self.assertIn('invalid_heading',self.codes())


class DemoAndDoctorTests(unittest.TestCase):
    def test_demo_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=make_demo(Path(tmp)/'同学体验')
            m=read_project(root)
            self.assertEqual(len(m['heads']),55)
            self.assertTrue(m['evidence']['passed'])
            self.assertEqual(m['evidence']['metrics']['claims'],56)
            self.assertFalse((root/'literature/evidence.csv').exists())

    def test_doctor_does_not_claim_verified(self):
        with patch('scripts.doctor.find_renderer',return_value=None):
            r=inspect_environment(); self.assertFalse(r['render_dependencies_present']);self.assertFalse(r['native_skill_loading_verified']);self.assertFalse(r['fonts_verified'])


@unittest.skipUnless(find_renderer() and importlib.util.find_spec('docx') and importlib.util.find_spec('fitz'),'render dependencies required')
class StressTests(unittest.TestCase):
    def test_40k_han_characters(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'project';fixture(root)
            lp=root/'literature/evidence.json'; ledger=json.loads(lp.read_text(encoding='utf-8')); by_id={c['id']:c for c in ledger['claims']}; source=ledger['sources'][0]; han=0
            profile_path=root/'context/layout-profile.json';profile=json.loads(profile_path.read_text(encoding='utf-8'))
            for h in profile['headings']:
                if h['level']==2 and int(h['text'].split()[0].split('.')[1])%2==0:h['level']=3
            profile_path.write_text(json.dumps(profile,ensure_ascii=False),encoding='utf-8')
            for p in sorted((root/'chapters').glob('*.md')):
                lines=[]
                for line in p.read_text(encoding='utf-8').splitlines():
                    if line.startswith('## '):
                        lines.append('#'+line if int(line.split()[1].split('.')[1])%2==0 else line);continue
                    if line.startswith('# '):lines.append(line);continue
                    body,cid=line.rsplit(' [[claim:',1);cid=cid[:-2]
                    body+='本段为人工模拟的机械排版压力测试材料，不代表任何真实实验或科研结论。'*24
                    han+=len(re.findall(r'[\u4e00-\u9fff]',body)); row=by_id[cid]; row['text']=body;row['review_sha256']=review_fingerprint(row,source);lines.append(body+' [[claim:'+cid+']]')
                p.write_text('\n'.join(lines)+'\n',encoding='utf-8')
            lp.write_text(json.dumps(ledger,ensure_ascii=False),encoding='utf-8')
            self.assertGreaterEqual(han,40000)
            report=build(root,Path(tmp)/'result');self.assertTrue(report['passed'],report);self.assertEqual(report['metrics']['toc_items'],55)
            print('STRESS JSON:',han,'Han characters;',report['metrics']['pages'],'pages;',report['metrics']['toc_items'],'entries;',report['renders'],'renders',flush=True)
