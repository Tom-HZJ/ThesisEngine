import copy
import json
import tempfile
import unittest
from pathlib import Path
from scripts.benchmark import WEIGHTS, prepare, read_json, score, sha, write_json


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.study=self.root/'study.json';self.out=self.root/'packet'
        data=b'Artificial benchmark task; not research.';(self.root/'task.txt').write_bytes(data)
        self.rows=[]
        for group in ('A','D'):
            name=group+'.md';(self.root/name).write_text('Synthetic output '+group,encoding='utf-8')
            self.rows.append({'case':'T1','group':group,'repeat':1,'model':'same-model','token_budget':100,'tokens_used':50,'author':'operator_'+group,'configuration':'fixture','task_sha256':sha(data),'output_file':name})
        self.cfg={'groups':['A','D'],'model':'same-model','token_budget':100,'repeats':1,'reviews_per_candidate':2,'cases':[{'id':'T1','task_file':'task.txt'}],'runs':self.rows}
        self.save()

    def save(self): write_json(self.study,self.cfg)
    def packet(self): return prepare(self.study,self.out,42)
    def reviews(self, name, fatal=False):
        p=self.root/(name+'.json');template=read_json(self.out/'review_packet/review_template.json');template['reviewer']=name
        for row in template['reviews']:
            row['scores']={k:4 for k in WEIGHTS};row['reasons']={k:'Synthetic grading fixture, not expert review' for k in WEIGHTS}
        if fatal:template['reviews'][0]['fatal_findings']=[{'locator':'paragraph 1','reason':'Injected fatal flag'}]
        write_json(p,template);return p
    def test_balanced_packet(self):
        r=self.packet();self.assertEqual(r['pending_independent_reviews'],4)
        m=read_json(self.out/'review_packet/manifest.json');self.assertNotIn('group',m['candidates'][0]);self.assertFalse((self.out/'review_packet/key.json').exists())
    def test_incomplete_matrix(self):
        self.rows.pop();self.save()
        with self.assertRaisesRegex(ValueError,'Incomplete'):self.packet()
    def test_wrong_model(self):
        self.rows[0]['model']='other';self.save()
        with self.assertRaisesRegex(ValueError,'Unmatched'):self.packet()
    def test_budget_overrun(self):
        self.rows[0]['tokens_used']=101;self.save()
        with self.assertRaisesRegex(ValueError,'exceeded'):self.packet()
    def test_task_changed(self):
        (self.root/'task.txt').write_text('changed',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'Task hash'):self.packet()
    def test_no_overwrite(self):
        self.packet()
        with self.assertRaises(FileExistsError):self.packet()
    def test_incomplete_reviews(self):
        self.packet();r=score(self.out,[self.reviews('r1')]);self.assertFalse(r['complete']);self.assertFalse(r['groups'])
    def test_complete_reviews(self):
        self.packet();r=score(self.out,[self.reviews('r1'),self.reviews('r2')]);self.assertTrue(r['complete']);self.assertEqual(r['groups']['A']['mean_score'],80)
    def test_fatal_flag(self):
        self.packet();r=score(self.out,[self.reviews('r1',True),self.reviews('r2')]);self.assertEqual(sum(g['fatal_flagged_candidates'] for g in r['groups'].values()),1);self.assertEqual(sum(g['ranking_eligible'] for g in r['groups'].values()),1)
    def test_author_cannot_review(self):
        self.packet()
        with self.assertRaisesRegex(ValueError,'author'):score(self.out,[self.reviews('operator_A')])
    def test_duplicate_reviewer(self):
        self.packet();r=self.reviews('r1')
        with self.assertRaisesRegex(ValueError,'Duplicate'):score(self.out,[r,r])
    def test_candidate_changed(self):
        self.packet();(self.out/'review_packet/B0001.md').write_text('changed',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'changed'):score(self.out,[])
    def test_blank_reason(self):
        self.packet();p=self.reviews('r1');r=read_json(p);r['reviews'][0]['reasons']['research']='';write_json(p,r)
        with self.assertRaisesRegex(ValueError,'Missing descriptive'):score(self.out,[p])
    def test_missing_review(self):
        self.packet();p=self.reviews('r1');r=read_json(p);r['reviews'].pop();write_json(p,r)
        with self.assertRaisesRegex(ValueError,'every candidate'):score(self.out,[p])
