"""Synthetic provider responses and real local PDF fixtures; no online claims."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError

from scripts.literature_catalog import discover, verify
from scripts.intake_pdf import intake, inspect_pdf

DOI = "10.99999/fixture"
TITLE = "Synthetic bibliography fixture"
REF = {"number":1, "title":TITLE, "doi":DOI, "first_author":"Zhang", "year":2025}
CR = {"DOI": DOI, "title":[TITLE], "author":[{"family":"Zhang"}], "issued":{"date-parts":[[2025]]}, "type":"journal-article"}
DC = {"id":DOI, "attributes":{"doi":DOI,"titles":[{"title":TITLE}],"creators":[{"familyName":"Zhang"}],"publicationYear":2025,"types":{"resourceTypeGeneral":"JournalArticle"}}}
EP = {"id":"12345","source":"MED","doi":DOI,"title":TITLE,"authorList":{"author":[{"lastName":"Zhang"}]},"pubYear":"2025"}


class FixtureClient:
    def __init__(self, cr=None, dc=None, ep=None, errors=None):
        self.rows = {"crossref":copy.deepcopy([CR] if cr is None else cr),
                     "datacite":copy.deepcopy([DC] if dc is None else dc),
                     "europepmc":copy.deepcopy([EP] if ep is None else ep)}
        self.errors = errors or {}
        self.calls = []

    def get(self, provider, path="", params=None):
        self.calls.append((provider,path,params))
        if provider in self.errors:
            raise self.errors[provider]
        rows = self.rows[provider]
        if provider == "crossref":
            if path and not rows:
                raise HTTPError("https://api.crossref.org/works",404,"not found",{},None)
            return {"message":rows[0] if path else {"items":rows}}
        if provider == "datacite":
            if path and not rows:
                raise HTTPError("https://api.datacite.org/dois",404,"not found",{},None)
            return {"data":rows[0] if path else rows}
        return {"resultList":{"result":rows}}


class CatalogTests(unittest.TestCase):
    def check(self, ref, client, expected, **kwargs):
        result=verify([ref],client=client,**kwargs)
        row=result["entries"][0]
        self.assertEqual(row["metadata_status"],expected,row)
        self.assertEqual(row["fulltext_status"],"FULLTEXT_PENDING")
        self.assertFalse(row["semantic_support_verified"])
        self.assertFalse(result["fulltext_downloaded"])
        self.assertEqual(result["transport"],"injected_client")
        return row

    def test_doi_across_three(self):
        row=self.check(REF,FixtureClient(),"VERIFIED")
        self.assertEqual(len(row["matched_records"]),3)

    def test_title_and_doi_only(self):
        self.check({"number":1,"title":TITLE,"doi":DOI},FixtureClient(),"VERIFIED")

    def test_wrong_title(self):
        self.check({**REF,"title":"Other study"},FixtureClient(),"MISMATCH")

    def test_wrong_first_author(self):
        self.check({**REF,"first_author":"Li"},FixtureClient(),"MISMATCH")

    def test_wrong_year(self):
        self.check({**REF,"year":2024},FixtureClient(),"MISMATCH")

    def test_provider_conflict(self):
        self.check(REF,FixtureClient(ep=[{**EP,"title":"Another title"}]),"CONFLICT_REVIEW_REQUIRED")

    def test_correction(self):
        row=self.check(REF,FixtureClient(cr=[{**CR,"updated-by":[{"type":"correction","DOI":"10.99999/correction"}]}]),"UPDATE_REVIEW_REQUIRED")
        self.assertTrue(row["update_notices"])

    def test_retraction_type(self):
        row=self.check(REF,FixtureClient(ep=[{**EP,"pubTypeList":{"pubType":["Retracted Publication"]}}]),"UPDATE_REVIEW_REQUIRED")
        self.assertFalse(row["retraction_clearance_verified"])

    def test_datacite_fallback(self):
        row=self.check(REF,FixtureClient(cr=[],ep=[]),"VERIFIED")
        self.assertEqual(row["matched_records"][0]["provider"],"datacite")
        self.assertEqual(row["provider_trace"][0]["status"],"NO_RECORD")

    def test_network_failure_is_not_fake(self):
        row=self.check(REF,FixtureClient(cr=[],dc=[],ep=[],errors={"crossref":URLError("offline"),"datacite":HTTPError("https://api.datacite.org",429,"limited",{},None)}),"UNVERIFIED")
        self.assertEqual(row["provider_trace"][1]["http_status"],429)

    def test_all_missing_is_unverified(self):
        self.check(REF,FixtureClient(cr=[],dc=[],ep=[]),"UNVERIFIED")

    def test_wrong_returned_doi_not_verified(self):
        other={**CR,"DOI":"10.99999/other"}
        self.check(REF,FixtureClient(cr=[other],dc=[],ep=[]),"UNVERIFIED")

    def test_no_doi_unique(self):
        ref={k:v for k,v in REF.items() if k!="doi"}
        self.check(ref,FixtureClient(),"VERIFIED")

    def test_title_only_is_candidate(self):
        self.check({"number":1,"title":TITLE},FixtureClient(),"CANDIDATE_ONLY")

    def test_title_only_two_dois_ambiguous(self):
        ref={k:v for k,v in REF.items() if k!="doi"}
        self.check(ref,FixtureClient(cr=[CR,{**CR,"DOI":"10.99999/other"}]),"AMBIGUOUS")

    def test_fuzzy_never_auto_verified(self):
        ref={k:v for k,v in REF.items() if k!="doi"};ref["title"]=TITLE+"s"
        row=self.check(ref,FixtureClient(),"UNVERIFIED")
        self.assertGreater(row["candidates"][0]["title_similarity"],0.9)

    def test_missing_author_not_accepted(self):
        ref={k:v for k,v in REF.items() if k!="doi"}
        self.check(ref,FixtureClient(cr=[{**CR,"author":[]}],dc=[],ep=[]),"UNVERIFIED")

    def test_pmid_lookup(self):
        ref={"number":1,"title":TITLE,"pmid":"12345"}
        c=FixtureClient()
        self.check(ref,c,"VERIFIED")
        self.assertEqual(len(c.calls),1)
        self.assertIn("EXT_ID:12345",c.calls[0][2]["query"])

    def test_discovery_dedup(self):
        c=FixtureClient();r=discover("synthetic bibliography",client=c)
        self.assertEqual(len(r["candidate_groups"]),1)
        self.assertEqual(len(r["candidate_groups"][0]["records"]),3)
        self.assertEqual(r["candidate_groups"][0]["metadata_status"],"DISCOVERED")
        self.assertFalse(r["fulltext_downloaded"])

    def test_duplicate_reference_number(self):
        with self.assertRaises(ValueError):verify([REF,REF],client=FixtureClient())

    def test_duplicate_doi(self):
        with self.assertRaises(ValueError):verify([REF,{**REF,"number":2}],client=FixtureClient())

    def test_invalid_identifier(self):
        with self.assertRaises(ValueError):verify([{**REF,"doi":"https://example.org/secret"}],client=FixtureClient())

    def test_malformed_provider_fails_closed(self):
        row=self.check(REF,FixtureClient(cr=[{"author":["not an author dict"]}],dc=[],ep=[]),"UNVERIFIED")
        self.assertEqual(row["provider_trace"][0]["status"],"UNAVAILABLE")


class PdfIntakeTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)

    def make_pdf(self,name="article.pdf",title=TITLE,doi=DOI,meta=TITLE):
        import fitz
        p=self.root/name
        with fitz.open() as d:
            page=d.new_page()
            if title:page.insert_text((72,72),title)
            if doi:page.insert_text((72,95),"doi: "+doi)
            if meta:d.set_metadata({"title":meta})
            d.save(p)
        return p

    def manifest(self,entries):
        p=self.root/"manifest.json"
        p.write_text(json.dumps(entries),encoding="utf-8");return p

    def test_title_doi_identity_candidate(self):
        p=self.make_pdf()
        _,r=inspect_pdf(p,REF)
        self.assertEqual(r["association_status"],"IDENTITY_CANDIDATE")
        self.assertFalse(r["read_completed"])
        self.assertTrue(r["manual_identity_review_required"])

    def test_title_only_wrong_doi(self):
        _,r=inspect_pdf(self.make_pdf(doi="10.99999/other"),REF)
        self.assertEqual(r["association_status"],"TITLE_MATCH_ONLY")
        self.assertFalse(r["expected_doi_seen"])

    def test_doi_mention_not_title_match(self):
        _,r=inspect_pdf(self.make_pdf(title="Different title",meta="Different title"),REF)
        self.assertEqual(r["association_status"],"MANUAL_REVIEW_REQUIRED")

    def test_empty_page_not_read(self):
        _,r=inspect_pdf(self.make_pdf(title="",doi="",meta=""),REF)
        self.assertTrue(r["scanned_or_no_first_page_text"])
        self.assertFalse(r["read_completed"])

    def test_copy_preserves_original_and_no_network(self):
        p=self.make_pdf();old=p.read_bytes()
        m=self.manifest([{"file":p.name,"reference":REF}]);out=self.root/"intake"
        r=intake(m,out)
        self.assertEqual((out/"ref-0001.pdf").read_bytes(),old)
        self.assertEqual(p.read_bytes(),old)
        self.assertEqual(r["items"][0]["sha256"],hashlib.sha256(old).hexdigest())
        self.assertFalse(r["network_used"])
        self.assertTrue((out/"intake-report.json").is_file())

    def test_batch_duplicate_pdf_rejected(self):
        p=self.make_pdf()
        m=self.manifest([{"file":p.name,"reference":REF},{"file":p.name,"reference":{**REF,"number":2}}]);out=self.root/"intake"
        with self.assertRaisesRegex(ValueError,"same PDF"):intake(m,out)
        self.assertFalse(out.exists())

    def test_refuses_overwrite(self):
        p=self.make_pdf();out=self.root/"intake";out.mkdir();keep=out/"keep";keep.write_text("keep")
        with self.assertRaises(ValueError):intake(self.manifest([{"file":p.name,"reference":REF}]),out)
        self.assertEqual(keep.read_text(),"keep")

    def test_invalid_pdf_does_not_publish_partial_batch(self):
        p=self.make_pdf();bad=self.root/"bad.pdf";bad.write_text("not a PDF")
        m=self.manifest([{"file":p.name,"reference":REF},{"file":bad.name,"reference":{**REF,"number":2}}]);out=self.root/"intake"
        with self.assertRaises(ValueError):intake(m,out)
        self.assertFalse(out.exists())
