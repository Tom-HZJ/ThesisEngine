"""Regression for natural multi-source literature-review paragraphs."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from scripts.quality_gate import evidence, review_fingerprint
from scripts.build_thesis import read_project
from test_build_thesis import fixture


class MultiSourceTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name);fixture(self.root,1)
        self.path=self.root/'literature/evidence.json'
        self.ledger=json.loads(self.path.read_text(encoding='utf-8'))
        self.primary=self.ledger['sources'][0]
        self.source=copy.deepcopy(self.primary)
        self.source.update(id='S2',scope='fixture second source',file='data/simulated/second.txt',
                           reference_number=2,reference_entry='[2] 第二份合成材料，非真实文献。')
        p=self.root/self.source['file'];p.write_text('Second synthetic evidence.',encoding='utf-8')
        self.source['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
        self.ledger['sources'].append(self.source)
        with (self.root/'literature/references.txt').open('a',encoding='utf-8') as f:f.write(self.source['reference_entry']+'\n')
        self.row=self.ledger['claims'][2]
        old=self.row['text'];new='【模拟】第一份资料提供分页验证示例[1]；第二份资料用于比较独立来源[2]。'
        self.row.update(text=new,supported_text='第一份资料提供分页验证示例[1]',
                        additional_evidence=[{'source':'S2','scope':self.source['scope'],'quote':'Second synthetic evidence.',
                        'locator':'line 1','support':'direct','supported_text':'第二份资料用于比较独立来源[2]',
                        'prohibited_extension':'No scientific conclusion.'}])
        p=self.root/self.row['chapter'];p.write_text(p.read_text(encoding='utf-8').replace(old,new),encoding='utf-8')
        self.sign()
    def sign(self):
        self.row['review_sha256']=review_fingerprint(self.row,[self.primary,self.source])
        self.path.write_text(json.dumps(self.ledger,ensure_ascii=False),encoding='utf-8')
    def codes(self):
        r=evidence(self.root,self.ledger,strict=True)
        self.assertFalse(r['passed'],r);return {e['code'] for e in r['errors']}
    def test_two_sources_in_one_paragraph(self):
        r=evidence(self.root,self.ledger,strict=True);self.assertTrue(r['passed'],r)
        self.assertTrue(read_project(self.root)['evidence']['passed'])
    def test_missing_second_quote(self):
        self.row['additional_evidence'][0]['quote']='not in source';self.sign()
        self.assertIn('quote_not_located',self.codes())
    def test_bad_anchor(self):
        self.row['additional_evidence'][0]['supported_text']='不存在的句子';self.sign()
        self.assertIn('source_anchor_missing',self.codes())
    def test_wrong_anchor_citation(self):
        self.row['additional_evidence'][0]['supported_text']=self.row['supported_text'];self.sign()
        self.assertIn('source_anchor_citation_missing',self.codes())
    def test_changed_second_source(self):
        (self.root/self.source['file']).write_text('changed',encoding='utf-8')
        self.assertIn('source_hash',self.codes())
    def test_modified_second_entry(self):
        p=self.root/'literature/references.txt';p.write_text(p.read_text(encoding='utf-8').replace('第二份合成材料','被替换的来源'),encoding='utf-8')
        self.assertIn('reference_source_mismatch',self.codes())
    def test_modified_link_invalidates_review(self):
        self.row['additional_evidence'][0]['locator']='line 2'
        self.assertIn('review_fingerprint_mismatch',self.codes())
    def test_legacy_gate_cannot_ignore_links(self):
        r=evidence(self.root,self.ledger)
        self.assertIn('multiple_sources_require_strict',{e['code'] for e in r['errors']})
    def test_unknown_second_source(self):
        self.row['additional_evidence'][0]['source']='missing'
        self.assertIn('unknown_source',self.codes())
    def test_duplicate_second_source(self):
        self.row['additional_evidence'].append(copy.deepcopy(self.row['additional_evidence'][0]));self.sign()
        self.assertIn('invalid_additional_source',self.codes())
