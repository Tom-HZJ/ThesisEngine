"""Live checks with public, known metadata; no private thesis inputs."""
import json
from scripts.literature_catalog import PublicClient, collect, verify

TITLE = "Climatic comparison of surface urban heat island using satellite remote sensing in Tehran and suburbs"
DOI = "10.1038/s41598-023-50757-2"
DATA_DOI = "10.48550/arxiv.1706.03762"


def main():
    c=PublicClient()
    # Exact DOI on Crossref with known correction; no DOI title search on Crossref;
    # PMID retrieval on Europe PMC; independent DataCite DOI retrieval.
    base={"number":1,"title":TITLE,"first_author":"Zargari","year":2024}
    checks={}
    cross=verify([{**base,"doi":DOI}],client=c,providers=("crossref",))["entries"][0]
    checks["crossref_doi_and_correction"]=cross["metadata_status"]=="UPDATE_REVIEW_REQUIRED" and bool(cross["matched_records"]) and any(u.get("type")=="correction" for u in cross["update_notices"])
    title=verify([base],client=c,providers=("crossref",))["entries"][0]
    checks["crossref_title_lookup"]=any(r["doi"]==DOI for r in title["matched_records"])
    europe=verify([{"number":1,"title":TITLE,"pmid":"38182674"}],client=c,providers=("europepmc",))["entries"][0]
    checks["europepmc_pmid"]=any(r["doi"]==DOI and r["pmid"]=="38182674" for r in europe["matched_records"])
    dc,trace=collect(c,("datacite",),doi=DATA_DOI)
    checks["datacite_doi"]=any(r["doi"]==DATA_DOI and r["titles"] for r in dc)
    print(json.dumps({"live_checks":checks,"crossref":cross,"title_lookup":title,"europepmc":europe,"datacite":{"records":dc,"trace":trace},"fulltext_downloaded":False},ensure_ascii=True,indent=2))
    return 0 if all(checks.values()) else 1


if __name__=="__main__":
    raise SystemExit(main())
