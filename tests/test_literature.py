import copy
import unittest
from urllib.error import HTTPError, URLError
from scripts.literature import doi_key, verify


# Deliberately synthetic Crossref-shaped data. No live DOI verification is implied.
REF = {'number': 1, 'doi': '10.99999/fixture', 'title': 'Synthetic study', 'first_author': 'Zhang', 'year': 2025}
WORK = {'DOI': '10.99999/fixture', 'title': ['Synthetic study'], 'author': [{'family': 'Zhang'}],
        'issued': {'date-parts': [[2025]]}, 'published-online': {'date-parts': [[2024]]}}


class LiteratureTests(unittest.TestCase):
    def setUp(self):
        self.ref = copy.deepcopy(REF)
        self.work = copy.deepcopy(WORK)

    def check(self, status):
        r = verify([self.ref], lambda _: self.work)
        self.assertEqual(r['entries'][0]['status'], status, r)
        self.assertEqual(r['metadata_matched'], status == 'METADATA_MATCH')
        self.assertFalse(r['semantic_support_verified'])
        self.assertFalse(r['retraction_clearance_verified'])
        self.assertEqual(r['mode'], 'injected_test')

    def test_match(self): self.check('METADATA_MATCH')
    def test_wrong_title(self): self.ref['title']='Different study'; self.check('MISMATCH')
    def test_wrong_author(self): self.ref['first_author']='Li'; self.check('MISMATCH')
    def test_wrong_year(self): self.ref['year']=2010; self.check('MISMATCH')
    def test_online_year(self): self.ref['year']=2024; self.check('METADATA_MATCH')
    def test_wrong_doi(self): self.work['DOI']='10.99999/other'; self.check('MISMATCH')
    def test_update(self): self.work['updated-by']=[{'type':'retraction'}]; self.check('UPDATE_REVIEW_REQUIRED')
    def test_notice(self): self.work['update-to']=[{'type':'correction'}]; self.check('UPDATE_REVIEW_REQUIRED')
    def test_no_doi(self): self.ref.pop('doi'); self.check('MANUAL_REVIEW_REQUIRED')
    def test_invalid_doi(self): self.ref['doi']='https://example.org/paper'; self.check('INVALID_OR_UNVERIFIED')
    def test_missing_author(self): self.work.pop('author'); self.check('MISMATCH')
    def test_duplicate_doi(self):
        r=verify([self.ref, {**self.ref, 'number':2}], lambda _: self.work)
        self.assertFalse(r['metadata_matched'])
    def test_duplicate_number(self):
        with self.assertRaises(ValueError): verify([self.ref,self.ref],lambda _:self.work)
    def test_empty(self):
        with self.assertRaises(ValueError): verify([],lambda _:self.work)
    def test_normalize(self): self.assertEqual(doi_key('https://doi.org/10.99999/FIXTURE'),REF['doi'])
    def test_not_found(self):
        def fail(_): raise HTTPError('https://api.crossref.org/',404,'not found',{},None)
        self.assertEqual(verify([self.ref],fail)['entries'][0]['status'],'UNVERIFIED')
    def test_rate_limit(self):
        def fail(_): raise HTTPError('https://api.crossref.org/',429,'rate limited',{},None)
        self.assertEqual(verify([self.ref],fail)['entries'][0]['status'],'UNVERIFIED')
    def test_network(self):
        def fail(_): raise URLError('offline')
        self.assertFalse(verify([self.ref],fail)['metadata_matched'])
