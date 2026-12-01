"""Self-contained synthetic fixtures, independent of the archived research project."""
import copy
import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.quality_gate import evidence, layout


def codes(report):
    return {e['code'] for e in report['errors']}


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root/'chapters').mkdir()
        (self.root/'literature').mkdir()
        self.source = self.root/'literature/source.txt'
        self.source.write_text('Synthetic fixture: reference group A has 10 records.',encoding='utf-8')
        self.chapter = self.root/'chapters/01.md'
        self.text = '【模拟】A组包含10条记录。'
        self.ledger = {'sources':[{'id':'S1','file':'literature/source.txt','sha256':hashlib.sha256(self.source.read_bytes()).hexdigest(),'kind':'SYNTHETIC','scope':'group A','locator':'synthetic fixture'}],
                       'claims':[{'id':'C1','chapter':'chapters/01.md','text':self.text,'kind':'SYNTHETIC','scope':'group A','source':'S1','quote':'group A has 10 records.','locator':'line 1','support':'direct','reviewer':'fixture author'}]}
        self.write()

    def write(self):
        self.chapter.write_text('# 第一章\n'+self.ledger['claims'][0]['text']+' [[claim:C1]]\n',encoding='utf-8')

    def check_bad(self,code):
        r = evidence(self.root,self.ledger)
        self.assertFalse(r['passed'])
        self.assertIn(code,codes(r))

    def test_valid_synthetic(self):
        r=evidence(self.root,self.ledger)
        self.assertTrue(r['passed'],r)
        self.assertEqual(r['metrics']['semantic_review'],'not automated')
        self.assertTrue(r['human_review_required'])

    def test_source_changed(self):
        self.source.write_text('changed',encoding='utf-8'); self.check_bad('source_hash')

    def test_scope_mismatch(self):
        self.ledger['claims'][0]['scope']='group B'; self.check_bad('scope_mismatch')

    def test_false_source_type(self):
        self.ledger['claims'][0]['kind']='MEASURED'; self.check_bad('kind_mismatch')

    def test_simulation_label_removed(self):
        self.ledger['claims'][0]['text']='A组包含10条记录。'; self.write(); self.check_bad('simulation_label')

    def test_quote_absent(self):
        self.ledger['claims'][0]['quote']='group B has 99 records.'; self.check_bad('quote_not_located')

    def test_support_not_reviewed(self):
        self.ledger['claims'][0]['support']='pending'; self.check_bad('support_review_missing')

    def test_changed_claim_text(self):
        self.chapter.write_text('【模拟】A组包含99条记录。 [[claim:C1]]\n',encoding='utf-8'); self.check_bad('claim_text_changed')

    def test_missing_marker(self):
        self.chapter.write_text(self.text,encoding='utf-8'); self.check_bad('claim_not_in_text')

    def test_empty_ledger(self):
        self.ledger={'sources':[],'claims':[]}; self.check_bad('empty_claim_set')

    def test_source_traversal(self):
        self.ledger['sources'][0]['file']='../outside.txt'; self.check_bad('source_unreadable')

    def test_duplicate_marker(self):
        self.chapter.write_text((self.text+' [[claim:C1]]\n')*2,encoding='utf-8'); self.check_bad('duplicate_marker')

    def test_malformed_marker(self):
        self.chapter.write_text(self.text+' [[claim:!]]\n',encoding='utf-8'); self.check_bad('malformed_marker')

    def test_unknown_source(self):
        self.ledger['claims'][0]['source']='missing'; self.check_bad('unknown_source')

    def test_blocked_claim(self):
        self.ledger['claims'][0]['kind']='BLOCKED'; self.check_bad('unresolved_claim')

    def test_unmarked_prose_not_semantically_verified(self):
        with self.chapter.open('a',encoding='utf-8') as f: f.write('Unreviewed claim not registered.\n')
        r=evidence(self.root,self.ledger)
        self.assertEqual(r['metrics']['unmarked_lines'],1)
        self.assertTrue(r['human_review_required'])


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'fixture.pdf'
        self.profile={'front_titles':['Abstract'],'toc_title':'Contents','headings':[{'text':'Chapter 1','level':1},{'text':'1.1 Scope','level':2},{'text':'Chapter 2','level':1},{'text':'References','level':1}]}
        self.pages=[(['Test cover'],''),(['Abstract','Synthetic layout fixture.'],'I'),(['Contents','Chapter 1.....1','1.1 Scope.....1'],'II'),(['Chapter 2.....2','References.....3'],'III'),(['Chapter 1','1.1 Scope','Test text.'],'1'),(['Chapter 2','Test text.'],'2'),(['References','Fixture only.'],'3')]

    def run_gate(self):
        import fitz
        with fitz.open() as doc:
            for lines,footer in self.pages:
                p=doc.new_page(width=595,height=842)
                for i,line in enumerate(lines): p.insert_text((80,120+i*22),line,fontsize=12)
                if footer: p.insert_text((295,800),footer,fontsize=10)
            doc.save(self.path)
        return layout(self.path,self.profile)

    def check_bad(self,code):
        r=self.run_gate(); self.assertFalse(r['passed']); self.assertIn(code,codes(r))

    def test_valid_multipage_toc(self):
        r=self.run_gate(); self.assertTrue(r['passed'],r); self.assertEqual(r['metrics']['toc_items'],4)

    def test_toc_continuation_title(self):
        self.pages[3][0].insert(0,'Contents(续)')
        # Use a Chinese CJK-capable font for this one line in a dedicated PDF.
        import fitz
        with fitz.open() as doc:
            for lines,footer in self.pages:
                p=doc.new_page(width=595,height=842)
                for i,line in enumerate(lines): p.insert_text((80,120+i*22),line,fontsize=12,fontname='china-s' if '续' in line else 'helv')
                if footer: p.insert_text((295,800),footer,fontsize=10)
            doc.save(self.path)
        r=layout(self.path,self.profile); self.assertIn('toc_continuation_title',codes(r))

    def test_body_on_toc_page(self):
        self.pages[3][0].extend(self.pages.pop(4)[0]); self.check_bad('body_not_separate')

    def test_chapter_on_previous_page(self):
        self.pages[4][0].extend(self.pages.pop(5)[0]); self.check_bad('chapter_not_separate')

    def test_wrong_toc_page(self):
        self.pages[3][0][0]='Chapter 2.....99'; self.check_bad('toc_entries_or_pages')

    def test_missing_toc_entry(self):
        self.pages[3][0].pop(); self.check_bad('toc_entries_or_pages')

    def test_bad_body_number(self):
        self.pages[4]=(self.pages[4][0],'4'); self.check_bad('body_page_numbers')

    def test_cover_number(self):
        self.pages[0]=(self.pages[0][0],'1'); self.check_bad('cover_footer')

    def test_blank_page(self):
        self.pages.insert(5,([],'')); self.check_bad('empty_page')

    def test_missing_heading(self):
        self.pages[4][0].remove('1.1 Scope'); self.check_bad('heading_missing_or_order')

    def test_abstract_not_separate(self):
        self.pages[1][0].insert(0,'Other text'); self.check_bad('front_not_separate')

    def test_duplicate_toc_title(self):
        self.pages[3][0].insert(0,'Contents'); self.check_bad('toc_title_count')
