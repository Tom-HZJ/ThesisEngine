"""Verify DOI metadata against Crossref; never infer citation support."""
import argparse
import json
import logging
import math
import ssl
import re
import time
import unicodedata
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


MAX_ATTEMPTS = 3
REQUEST_TIMEOUT = 12
MAX_RETRY_AFTER = 10
TRANSIENT_HTTP = {408, 429, 500, 502, 503, 504}
LOG = logging.getLogger(__name__)


def retry_delay(exc, attempt):
    """Return a bounded wait for a transient failure, or None to stop.

    The attempt index is zero based. Never retry a permanent HTTP error,
    TLS verification error, malformed metadata, or a server-directed wait
    longer than our request budget. A long Retry-After must not be shortened.
    """
    if attempt >= MAX_ATTEMPTS - 1:
        return None
    delay = float(2 ** attempt)
    if isinstance(exc, HTTPError):
        if exc.code not in TRANSIENT_HTTP:
            return None
        raw = (exc.headers.get('Retry-After', '') if exc.headers else '').strip()
        if raw:
            try:
                if raw.isascii() and raw.isdecimal():
                    wait = int(raw)
                else:
                    target = parsedate_to_datetime(raw)
                    if target.tzinfo is None:
                        return None
                    wait = max(0, math.ceil((target - datetime.now(timezone.utc)).total_seconds()))
            except (ValueError, TypeError, OverflowError):
                return None
            if wait > MAX_RETRY_AFTER:
                return None
            delay = max(delay, wait)
        return delay
    if isinstance(exc, ssl.SSLError):
        return None
    if isinstance(exc, URLError):
        return None if isinstance(exc.reason, ssl.SSLError) else delay
    if isinstance(exc, (TimeoutError, ConnectionError, IncompleteRead)):
        return delay
    return None


def read_public_json(opener, request, max_bytes):
    """One HTTP attempt; parsing failures and oversized responses fail closed."""
    with opener.open(request, timeout=REQUEST_TIMEOUT) as response:
        body = response.read(max_bytes + 1)
    if len(body) > max_bytes:
        raise ValueError('metadata response exceeds size limit')
    return json.loads(body)


def wait_for_retry(exc, attempt, provider):
    delay = retry_delay(exc, attempt)
    if delay is None:
        return False
    # Only provider and failure category: no query, DOI, headers or private paths.
    reason = f'HTTP {exc.code}' if isinstance(exc, HTTPError) else type(exc).__name__
    LOG.warning('%s temporary failure (%s); retry %d/%d after %.1fs',
                provider, reason, attempt + 1, MAX_ATTEMPTS - 1, delay)
    time.sleep(delay)
    return True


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
    request = Request(url, headers={'User-Agent': 'ThesisEngine metadata verification', 'Accept': 'application/json'})
    opener = build_opener(NoRedirect())
    try:
        for attempt in range(MAX_ATTEMPTS):
            try:
                payload = read_public_json(opener, request, 2_000_000)
                if not isinstance(payload, dict) or payload.get('status') != 'ok' or not isinstance(payload.get('message'), dict):
                    raise ValueError('unexpected Crossref response')
                return payload['message']
            except (URLError, TimeoutError, ConnectionError, IncompleteRead) as exc:
                if not wait_for_retry(exc, attempt, 'crossref'):
                    raise
        raise RuntimeError('unreachable')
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
        except (URLError, TimeoutError, OSError, IncompleteRead) as exc:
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
