"""Verify DOI metadata against Crossref; never infer citation support."""
import argparse
import json
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def doi_key(value):
    if not isinstance(value, str):
        raise ValueError('DOI must be a string')
    value = re.sub(r'^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)', '', value.strip(), flags=re.I)
    if len(value) > 512 or not re.fullmatch(r'10\.\d{4,9}/[!-~]+', value):
        raise ValueError('unsupported DOI syntax')
    return value.lower()


def key(value):
    if not isinstance(value, str):
        return ''
    return re.sub(r'[\W_]+', '', unicodedata.normalize('NFKC', value).casefold())


def fetch_crossref(doi):
    # Only the DOI is sent. Redirects, arbitrary hosts and oversized payloads are refused.
    url = 'https://api.crossref.org/works/' + quote(doi_key(doi), safe='')
    request = Request(url, headers={'User-Agent': 'ThesisEngine/0.3 metadata verification', 'Accept': 'application/json'})
    try:
        with build_opener(NoRedirect()).open(request, timeout=12) as response:
            body = response.read(2_000_001)
        if len(body) > 2_000_000:
            raise ValueError('metadata response exceeds size limit')
        payload = json.loads(body)
        if payload.get('status') != 'ok' or not isinstance(payload.get('message'), dict):
            raise ValueError('unexpected Crossref response')
        return payload['message']
    finally:
        time.sleep(0.25)


def compare(ref, work):
    """Strict match of supplied bibliographic fields, not a full-text review."""
    titles = [t for t in work.get('title', []) if isinstance(t, str)]
    authors = work.get('author') or []
    first = (authors[0].get('family') or authors[0].get('name') or '') if authors else ''
    years = set()
    for field in ('issued', 'published', 'published-print', 'published-online'):
        parts = (work.get(field) or {}).get('date-parts') or []
        if parts and parts[0] and type(parts[0][0]) is int:
            years.add(parts[0][0])
    checks = {'doi': doi_key(ref['doi']) == doi_key(work.get('DOI', '')),
              'title': bool(key(ref['title'])) and key(ref['title']) in {key(t) for t in titles},
              'first_author': bool(key(ref['first_author'])) and key(ref['first_author']) == key(first),
              'year': ref['year'] in years}
    updates = []
    for field in ('updated-by', 'update-to'):
        for update in work.get(field) or []:
            updates.append({'direction': field, 'doi': update.get('DOI'), 'type': update.get('type'), 'source': update.get('source')})
    status = 'METADATA_MATCH' if all(checks.values()) else 'MISMATCH'
    if updates or any('retract' in t.casefold() for t in titles):
        status = 'UPDATE_REVIEW_REQUIRED'
    return {'status': status, 'checks': checks, 'metadata': {'doi': work.get('DOI'), 'titles': titles,
            'first_author': first, 'years': sorted(years), 'journal': work.get('container-title', [])}, 'updates': updates}


def verify(refs, fetch=fetch_crossref):
    if not isinstance(refs, list) or not refs or len(refs) > 500:
        raise ValueError('references must contain 1-500 entries')
    seen_numbers, seen_dois, rows = set(), set(), []
    for ref in refs:
        if not isinstance(ref, dict):
            raise ValueError('reference must be an object')
        n = ref.get('number')
        if type(n) is not int or n < 1 or n in seen_numbers:
            raise ValueError('invalid or duplicate reference number')
        seen_numbers.add(n)
        row = {'number': n}
        try:
            if not ref.get('doi'):
                row['status'] = 'MANUAL_REVIEW_REQUIRED'
            else:
                doi = doi_key(ref['doi'])
                if doi in seen_dois:
                    raise ValueError('duplicate DOI')
                seen_dois.add(doi)
                if not key(ref.get('title')) or not key(ref.get('first_author')) or type(ref.get('year')) is not int:
                    raise ValueError('title, first_author and integer year required')
                row.update(compare(ref, fetch(doi)))
        except HTTPError as exc:
            row.update(status='UNVERIFIED', reason=f'Crossref HTTP {exc.code}')
        except (URLError, TimeoutError, OSError) as exc:
            row.update(status='UNVERIFIED', reason=type(exc).__name__)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            row.update(status='INVALID_OR_UNVERIFIED', reason=str(exc))
        rows.append(row)
    return {'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'provider': 'Crossref',
            'mode': 'live' if fetch is fetch_crossref else 'injected_test', 'metadata_matched': all(r['status']=='METADATA_MATCH' for r in rows),
            'entries': rows, 'semantic_support_verified': False, 'retraction_clearance_verified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('references', type=Path)
    args = parser.parse_args()
    try:
        report = verify(json.loads(args.references.read_text(encoding='utf-8')))
    except (OSError, ValueError, TypeError) as exc:
        report = {'metadata_matched': False, 'error': str(exc)}
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0 if report['metadata_matched'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
