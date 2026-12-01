"""Numbered citation formatting and source-order checks with a synthetic CSL fixture."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.bibliography import blob_sha, citation_order, render, style_bytes, validate

A={'id':'ref_a','type':'article-journal','title':'Synthetic academic fixture',
   'author':[{'family':'Zhang','given':'San'}],'issued':{'date-parts':[[2025]]},
   'container-title':'Fixture journal','volume':'1','page':'1-3','DOI':'10.99999/fixture'}
B={'id':'ref_b','type':'thesis','title':'中文合成测试材料','author':[{'literal':'测试作者'}],
   'issued':{'date-parts':[[2024]]},'publisher':'虚构测试单位','publisher-place':'测试城市'}
STYLE=b"""<style xmlns="http://purl.org/net/xbiblio/csl" class="in-text" version="1.0">
<info><title>Synthetic test only</title><id>https://example.org/fixture</id><updated>2026-12-01T00:00:00+00:00</updated></info>
<citation><layout prefix="[" suffix="]" delimiter=","><text variable="citation-number"/></layout></citation>
<bibliography second-field-align="flush"><layout suffix="."><text variable="citation-number" prefix="[" suffix="]"/><group delimiter=". "><text variable="title"/><text variable="DOI"/></group></layout></bibliography></style>"""


class ValidationTests(unittest.TestCase):
    def test_preserve_records(self):
        refs=[copy.deepcopy(A),copy.deepcopy(B)]
        self.assertEqual(validate(refs),refs)

    def test_duplicate_id(self):
        with self.assertRaisesRegex(ValueError,'duplicate stable'):validate([A,A])

    def test_duplicate_doi(self):
        with self.assertRaisesRegex(ValueError,'Duplicate DOI'):validate([A,{**A,'id':'ref_c'}])

    def test_no_author_guessing(self):
        with self.assertRaisesRegex(ValueError,'author'):validate([{**B,'author':[]}])

    def test_no_imputed_year(self):
        with self.assertRaisesRegex(ValueError,'date-parts'):validate([{**A,'issued':{}}])

    def test_bad_calendar_date(self):
        with self.assertRaises(ValueError):validate([{**A,'issued':{'date-parts':[[2025,2,30]]}}])

    def test_missing_thesis_school(self):
        with self.assertRaisesRegex(ValueError,'publisher'):validate([{**B,'publisher':''}])

    def test_online_date_required(self):
        ref={**A,'type':'article','publisher':'Synthetic archive','URL':'https://example.org/fixture'}
        with self.assertRaises(ValueError):validate([ref])
        self.assertEqual(validate([{**ref,'accessed':{'date-parts':[[2026,12,1]]}}])[0]['type'],'article')

    def test_style_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'wrong.csl';p.write_bytes(STYLE)
            with self.assertRaisesRegex(ValueError,'pinned'):style_bytes('2025',p)

    def test_blob_hash(self):
        self.assertEqual(blob_sha(b''),'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391')


class OrderTests(unittest.TestCase):
    def order(self,text,count=2):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);(r/'chapters').mkdir()
            (r/'chapters/01.md').write_text('# 绪论\n'+text,encoding='utf-8')
            return citation_order(r,count)

    def test_correct_order_and_reuse(self):
        self.assertTrue(self.order('甲[1]，乙[2]；再次讨论甲[1]。 [[claim:C1]]')['passed'])

    def test_out_of_order(self):
        self.assertFalse(self.order('先引用[2]，后引用[1]。')['order_matches'])

    def test_undefined_and_unused(self):
        r=self.order('仅引用[3]。');self.assertEqual(r['unused'],[1,2]);self.assertEqual(r['undefined'][0]['number'],3)

    def test_zero_and_leading_zero_are_not_valid(self):
        r=self.order('有效[1][2]，无效[0][01]。');self.assertFalse(r['passed']);self.assertEqual(len(r['undefined']),2)

    def test_unsupported_group(self):
        r=self.order('范围[1-2]。');self.assertTrue(r['unsupported_groups']);self.assertFalse(r['passed'])


@unittest.skipUnless(shutil.which('pandoc'),'requires local Pandoc')
class RenderTests(unittest.TestCase):
    def test_synthetic_style_preserves_order(self):
        lines,warnings=render([A,B],STYLE)
        self.assertEqual(len(lines),2)
        self.assertTrue(lines[0].startswith('[1] '))
        self.assertIn('10.99999/fixture',lines[0])
        self.assertTrue(lines[1].startswith('[2] '))
        self.assertIn(B['title'],lines[1])
    def test_chinese_first(self):
        lines,_=render([B,A],STYLE)
        self.assertIn(B['title'],lines[0]);self.assertIn(A['title'],lines[1])
