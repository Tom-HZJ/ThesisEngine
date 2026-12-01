"""Public bibliographic discovery/identity checks; no full-text download or approval."""
from __future__ import annotations

import argparse
import json
import re
import time
import unicodedata
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, build_opener

from scripts.literature import NoRedirect, doi_key

PROVIDERS = ("crossref", "datacite", "europepmc")
BASES = {
    "crossref": "https://api.crossref.org/works",
    "datacite": "https://api.datacite.org/dois",
    "europepmc": "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
}


def now():
    return datetime.now(timezone.utc).isoformat()


def canonical(text):
    """Conservative equality: preserve interior punctuation and scientific symbols."""
    if not isinstance(text, str):
        return ""
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split()).rstrip(".。").strip()


def clean(text):
    return text.strip() if isinstance(text, str) else ""


def optional_doi(value):
    try:
        return doi_key(value) if value else None
    except ValueError:
        return None


def year(value):
    s = str(value)
    return int(s) if re.fullmatch(r"[12]\d{3}", s) else None


def safe_phrase(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def record(provider, titles, author, years, doi=None, pmid=None, identity=None, updates=None, kind=None):
    titles = list(dict.fromkeys(clean(t) for t in titles if 0 < len(clean(t)) <= 2000))
    if not titles:
        return None
    doi = optional_doi(doi)
    pmid = str(pmid) if pmid and re.fullmatch(r"\d+", str(pmid)) else None
    # Generated links, not arbitrary publisher URLs. No full text is fetched.
    url = "https://doi.org/" + quote(doi, safe="/") if doi else (
        "https://pubmed.ncbi.nlm.nih.gov/" + pmid + "/" if pmid else None)
    return {
        "provider": provider, "titles": titles, "first_author": clean(author),
        "years": sorted({y for v in years if (y := year(v)) is not None}),
        "doi": doi, "pmid": pmid, "provider_id": clean(identity),
        "url": url, "kind": clean(kind), "updates": updates or [],
    }


def crossref_record(work):
    authors = work.get("author") or []
    first = authors[0] if authors else {}
    years = []
    for field in ("issued", "published", "published-print", "published-online"):
        parts = (work.get(field) or {}).get("date-parts") or []
        if parts and parts[0]:
            years.append(parts[0][0])
    updates = [{"type": u.get("type"), "doi": optional_doi(u.get("DOI")), "direction": field}
               for field in ("updated-by", "update-to") for u in work.get(field) or []]
    return record("crossref", work.get("title") or [], first.get("family") or first.get("name"),
                  years, work.get("DOI"), identity=work.get("DOI"), updates=updates,
                  kind=work.get("type"))


def datacite_record(item):
    work = item["attributes"]
    authors = work.get("creators") or []
    first = authors[0] if authors else {}
    updates = []
    for rel in work.get("relatedIdentifiers") or []:
        relation = clean(rel.get("relationType"))
        if any(word in relation.lower() for word in ("retract", "correct", "obsolete", "replace", "version")):
            updates.append({"type": relation, "identifier": clean(rel.get("relatedIdentifier"))})
    return record("datacite", [t.get("title") for t in work.get("titles") or []],
                  first.get("familyName") or first.get("name"), [work.get("publicationYear")],
                  work.get("doi"), identity=item.get("id"), updates=updates,
                  kind=(work.get("types") or {}).get("resourceTypeGeneral"))


def europe_record(work):
    authors = (work.get("authorList") or {}).get("author") or []
    first = authors[0] if authors else {}
    years = [work.get("pubYear")]
    for field in ("firstPublicationDate", "electronicPublicationDate", "printPublicationDate"):
        if clean(work.get(field)):
            years.append(work[field][:4])
    publication_types = (work.get("pubTypeList") or {}).get("pubType") or []
    if isinstance(publication_types, str):
        publication_types = [publication_types]
    updates = []
    for t in publication_types:
        if any(word in str(t).lower() for word in ("retract", "erratum", "correction", "expression of concern")):
            updates.append({"type": t})
    pmid = work.get("pmid") or (work.get("id") if work.get("source") == "MED" else None)
    return record("europepmc", [work.get("title")], first.get("lastName") or first.get("collectiveName"),
                  years, work.get("doi"), pmid, clean(work.get("source")) + ":" + clean(work.get("id")),
                  updates, "; ".join(str(t) for t in publication_types))


class PublicClient:
    """Bounded, sequential, fixed-provider requests. No credentials or cookies."""
    def __init__(self):
        self.cache = {}
        self.last = {}
        self.opener = build_opener(NoRedirect())

    def get(self, provider, path="", params=None):
        url = BASES[provider] + path
        if params:
            url += "?" + urlencode(params)
        if url in self.cache:
            return self.cache[url]
        for attempt in range(2):
            delay = 1.05 - (time.monotonic() - self.last.get(provider, -100))
            if delay > 0:
                time.sleep(delay)
            self.last[provider] = time.monotonic()
            req = Request(url, headers={"User-Agent": "ThesisEngine/0.4 metadata-only (https://github.com/Tom-HZJ/ThesisEngine)", "Accept": "application/json"})
            try:
                with self.opener.open(req, timeout=12) as response:
                    body = response.read(4_000_001)
                if len(body) > 4_000_000:
                    raise ValueError("metadata response exceeds limit")
                data = json.loads(body)
                if len(self.cache) >= 64:
                    self.cache.pop(next(iter(self.cache)))
                self.cache[url] = data
                return data
            except HTTPError as exc:
                if exc.code not in (429, 503) or attempt:
                    raise
                raw = exc.headers.get("Retry-After", "") if exc.headers else ""
                if raw and (not raw.isdigit() or int(raw) > 3):
                    raise
                time.sleep(max(1, int(raw or "1")))
        raise RuntimeError("unreachable")


def fetch_records(client, provider, *, title="", doi=None, pmid=None, query="", limit=5):
    if provider == "crossref":
        if pmid and not doi:
            return []
        if doi:
            payload = client.get(provider, "/" + quote(doi, safe="/"))
            raw = [payload["message"]]
        else:
            payload = client.get(provider, params={"query.bibliographic" if query else "query.title": query or title, "rows": limit})
            raw = payload["message"]["items"]
        convert = crossref_record
    elif provider == "datacite":
        if pmid and not doi:
            return []
        if doi:
            raw = [client.get(provider, "/" + quote(doi, safe="/"))["data"]]
        else:
            raw = client.get(provider, params={"query": "titles.title:" + safe_phrase(title) if title else safe_phrase(query), "page[size]": limit})["data"]
        convert = datacite_record
    elif provider == "europepmc":
        q = ("DOI:" + safe_phrase(doi)) if doi else (
            "EXT_ID:" + pmid + " AND SRC:MED" if pmid else (
                "TITLE:" + safe_phrase(title) if title else safe_phrase(query)))
        raw = client.get(provider, params={"query": q, "format": "json", "resultType": "core", "pageSize": limit})["resultList"]["result"]
        convert = europe_record
    else:
        raise ValueError("unknown provider")
    if not isinstance(raw, list):
        raise ValueError("unexpected metadata collection")
    return [r for item in raw[:limit] if (r := convert(item)) is not None]


def collect(client, providers=PROVIDERS, **kwargs):
    candidates, trace = [], []
    for provider in providers:
        if kwargs.get("pmid") and not kwargs.get("doi") and provider != "europepmc":
            trace.append({"provider": provider, "status": "NOT_APPLICABLE", "count": 0})
            continue
        try:
            rows = fetch_records(client, provider, **kwargs)
            candidates.extend(rows)
            trace.append({"provider": provider, "status": "OK" if rows else "NO_RESULT", "count": len(rows)})
        except HTTPError as exc:
            trace.append({"provider": provider, "status": "NO_RECORD" if exc.code == 404 else "UNAVAILABLE", "http_status": exc.code, "count": 0})
        except (URLError, OSError, TimeoutError, ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
            trace.append({"provider": provider, "status": "UNAVAILABLE", "reason": type(exc).__name__, "count": 0})
    return candidates, trace


def match_fields(ref, row):
    title = canonical(ref.get("title"))
    first = canonical(ref.get("first_author"))
    yr = ref.get("year")
    doi = ref.get("doi")
    pmid = ref.get("pmid")
    checks = {"title": bool(title) and title in {canonical(t) for t in row["titles"]}}
    if first:
        checks["first_author"] = None if not row["first_author"] else first == canonical(row["first_author"])
    if yr is not None:
        checks["year"] = None if not row["years"] else yr in row["years"]
    if doi:
        checks["doi"] = None if not row["doi"] else doi == row["doi"]
    if pmid:
        checks["pmid"] = None if not row["pmid"] else pmid == row["pmid"]
    return checks


def validate_reference(ref):
    if not isinstance(ref, dict):
        raise ValueError("reference must be an object")
    number = ref.get("number")
    if type(number) is not int or number < 1:
        raise ValueError("positive integer reference number required")
    title = ref.get("title")
    if not isinstance(title, str) or not canonical(title) or len(title) > 1000:
        raise ValueError("nonempty title, at most 1000 characters, required")
    author = ref.get("first_author", "")
    if not isinstance(author, str) or len(author) > 200:
        raise ValueError("invalid first_author")
    yr = ref.get("year")
    if yr is not None and (type(yr) is not int or not 1000 <= yr <= 2999):
        raise ValueError("invalid year")
    pmid = ref.get("pmid")
    if pmid is not None and not re.fullmatch(r"\d{1,12}", str(pmid)):
        raise ValueError("invalid PMID")
    return {"number": number, "title": title.strip(), "first_author": author.strip(), "year": yr,
            "doi": doi_key(ref["doi"]) if ref.get("doi") else None,
            "pmid": str(pmid) if pmid is not None else None}


def identity(row):
    if row["doi"]:
        return "doi:" + row["doi"]
    if row["pmid"]:
        return "pmid:" + row["pmid"]
    return row["provider"] + ":" + row["provider_id"]


def evaluate(ref, candidates, trace):
    scored = []
    for row in candidates:
        checks = match_fields(ref, row)
        similarity = max((SequenceMatcher(None, canonical(ref["title"]), canonical(t), autojunk=False).ratio() for t in row["titles"]), default=0)
        scored.append({**row, "checks": checks, "title_similarity": round(similarity, 4)})
    scored.sort(key=lambda r: (all(v is True for v in r["checks"].values()), r["title_similarity"]), reverse=True)
    matches = [r for r in scored if all(v is True for v in r["checks"].values())]
    # Crossref/DataCite and Europe PMC often index the same DOI, not independent evidence.
    if ref["doi"] or ref["pmid"]:
        same = [r for r in scored if (ref["doi"] and r["doi"] == ref["doi"]) or (ref["pmid"] and r["pmid"] == ref["pmid"])]
        conflicts = [r for r in same if any(v is False for v in r["checks"].values())]
        if conflicts:
            status = "MISMATCH" if not matches else "CONFLICT_REVIEW_REQUIRED"
        elif matches:
            status = "VERIFIED"
        else:
            status = "UNVERIFIED"
        related = same
    else:
        # Exact title alone is never sufficient to auto-verify a no-ID citation.
        groups = {identity(r) for r in matches if r["doi"] or r["pmid"] or r["provider_id"]}
        related = [r for r in scored if identity(r) in groups]
        if len(groups) > 1:
            status = "AMBIGUOUS"
        elif not groups:
            status = "UNVERIFIED"
        elif not ref["first_author"] or ref["year"] is None:
            status = "CANDIDATE_ONLY"
        elif any(any(v is False for v in r["checks"].values()) for r in related):
            status = "CONFLICT_REVIEW_REQUIRED"
        else:
            status = "VERIFIED"
    notices = [dict(provider=r["provider"], **u) for r in related for u in r["updates"]]
    if status == "VERIFIED" and notices:
        status = "UPDATE_REVIEW_REQUIRED"
    return {"reference": ref, "metadata_status": status, "matched_records": matches,
            "candidates": scored, "provider_trace": trace, "update_notices": notices,
            "fulltext_status": "FULLTEXT_PENDING", "semantic_support_verified": False,
            "retraction_clearance_verified": False}


def verify(refs, client=None, providers=PROVIDERS):
    if not isinstance(refs, list) or not 1 <= len(refs) <= 500:
        raise ValueError("provide 1-500 references")
    valid = [validate_reference(r) for r in refs]
    if len({r["number"] for r in valid}) != len(valid):
        raise ValueError("duplicate reference number")
    ids = [r["doi"] for r in valid if r["doi"]]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate DOI; review reference list")
    transport = "public_http" if client is None or type(client) is PublicClient else "injected_client"
    client = client or PublicClient()
    entries = []
    for ref in valid:
        candidates, trace = collect(client, providers, title=ref["title"], doi=ref["doi"], pmid=ref["pmid"])
        entries.append(evaluate(ref, candidates, trace))
    return {"checked_at_utc": now(), "mode": "public_metadata_only", "transport": transport, "entries": entries,
            "all_verified": all(e["metadata_status"] == "VERIFIED" for e in entries),
            "fulltext_downloaded": False, "semantic_support_verified": False}


def discover(query, limit=5, client=None, providers=PROVIDERS):
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 300 or type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("public query: 2-300 characters; limit: 1-20 per source")
    candidates, trace = collect(client or PublicClient(), providers, query=query.strip(), limit=limit)
    groups = {}
    for r in candidates:
        groups.setdefault(identity(r), []).append(r)
    return {"checked_at_utc": now(), "query": query.strip(), "transport": "public_http" if client is None or type(client) is PublicClient else "injected_client", "provider_trace": trace,
            "candidate_groups": [{"identity": k, "records": v, "metadata_status": "DISCOVERED",
                                  "fulltext_status": "FULLTEXT_PENDING"} for k, v in groups.items()],
            "fulltext_downloaded": False, "semantic_support_verified": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    v = sub.add_parser("verify"); v.add_argument("references", type=Path)
    d = sub.add_parser("discover"); d.add_argument("query"); d.add_argument("--limit", type=int, default=5)
    for cmd in (v, d):
        cmd.add_argument("--output", type=Path)
        cmd.add_argument("--providers", nargs="+", choices=PROVIDERS, default=list(PROVIDERS))
    args = p.parse_args()
    try:
        if args.output and (args.output.exists() or not args.output.parent.is_dir()):
            raise ValueError("output must be a new file with existing parent")
        providers = tuple(dict.fromkeys(args.providers))
        report = verify(json.loads(args.references.read_text(encoding="utf-8")), providers=providers) if args.command == "verify" else discover(args.query, args.limit, providers=providers)
        data = json.dumps(report, ensure_ascii=True, indent=2) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as f:
                f.write(data)
        print(data, end="")
        return 0 if (report["all_verified"] if args.command == "verify" else bool(report["candidate_groups"])) else 1
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"error": str(exc), "all_verified": False}, ensure_ascii=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
