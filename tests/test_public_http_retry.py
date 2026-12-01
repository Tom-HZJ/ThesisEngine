"""Network-free regression for the public metadata retry policy."""
import json
import ssl
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from http.client import IncompleteRead
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

from scripts.literature import fetch_crossref, retry_delay
from scripts.literature_catalog import PublicClient, verify


URL = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search'
PAYLOAD = {'resultList': {'result': []}}


def http(code, after=None):
    headers = {} if after is None else {'Retry-After': after}
    return HTTPError(URL, code, 'fixture', headers, None)


def response(data):
    r = MagicMock()
    r.__enter__.return_value.read.return_value = json.dumps(data).encode()
    return r


class RetryPolicyTests(unittest.TestCase):
    def test_backoff_and_attempt_limit(self):
        self.assertEqual(retry_delay(TimeoutError(), 0), 1)
        self.assertEqual(retry_delay(TimeoutError(), 1), 2)
        self.assertIsNone(retry_delay(TimeoutError(), 2))

    def test_transient_http_codes(self):
        for code in (408,429,500,502,503,504):
            with self.subTest(code=code):
                self.assertEqual(retry_delay(http(code), 0), 1)

    def test_retry_after_minimum(self):
        self.assertEqual(retry_delay(http(429, '5'), 0), 5)
        self.assertEqual(retry_delay(http(429, '0'), 1), 2)

    def test_retry_after_http_date(self):
        target = datetime.now(timezone.utc) + timedelta(seconds=5)
        delay = retry_delay(http(503, format_datetime(target, usegmt=True)), 0)
        self.assertTrue(3 <= delay <= 5, delay)

    def test_long_or_invalid_retry_after_is_not_shortened(self):
        for value in ('11', '3600', 'invalid', '-1'):
            with self.subTest(value=value):
                self.assertIsNone(retry_delay(http(429, value), 0))

    def test_permanent_and_tls_failures(self):
        for exc in (http(400),http(403),http(404),http(302),
                    URLError(ssl.SSLCertVerificationError('fixture')),
                    ssl.SSLError('fixture'),ValueError('invalid JSON')):
            with self.subTest(exc=type(exc).__name__):
                self.assertIsNone(retry_delay(exc, 0))

    def test_incomplete_read_is_transient(self):
        self.assertEqual(retry_delay(IncompleteRead(b'{}'),0),1)


class TransportTests(unittest.TestCase):
    def client(self, outcomes):
        c = PublicClient()
        c.opener = MagicMock()
        c.opener.open.side_effect = outcomes
        return c

    @patch('scripts.literature.time.sleep')
    def test_timeout_then_success_and_cached(self, sleep):
        c = self.client([TimeoutError('first'),response(PAYLOAD)])
        self.assertEqual(c.get('europepmc'),PAYLOAD)
        self.assertEqual(c.get('europepmc'),PAYLOAD)
        self.assertEqual(c.opener.open.call_count,2)
        sleep.assert_any_call(1.0)

    @patch('scripts.literature.time.sleep')
    def test_two_retries_then_success(self, sleep):
        c = self.client([URLError('network'),http(503),response(PAYLOAD)])
        self.assertEqual(c.get('europepmc'),PAYLOAD)
        self.assertEqual(c.opener.open.call_count,3)
        sleep.assert_any_call(1.0)
        sleep.assert_any_call(2.0)

    @patch('scripts.literature.time.sleep')
    def test_exhausted_timeout_remains_unverified(self, sleep):
        c = self.client([TimeoutError(),TimeoutError(),TimeoutError()])
        report = verify([{'number':1,'title':'Synthetic fixture','pmid':'12345'}],
                        client=c,providers=('europepmc',))
        self.assertFalse(report['all_verified'])
        row = report['entries'][0]
        self.assertEqual(row['metadata_status'],'UNVERIFIED')
        self.assertEqual(row['provider_trace'][0]['status'],'UNAVAILABLE')
        self.assertEqual(c.opener.open.call_count,3)
        self.assertFalse(c.cache)

    @patch('scripts.literature.time.sleep')
    def test_permanent_http_no_retry(self, sleep):
        c = self.client([http(404),response(PAYLOAD)])
        with self.assertRaises(HTTPError):
            c.get('crossref')
        self.assertEqual(c.opener.open.call_count,1)

    @patch('scripts.literature.time.sleep')
    def test_long_retry_after_no_retry(self,sleep):
        c = self.client([http(429,'60'),response(PAYLOAD)])
        with self.assertRaises(HTTPError):
            c.get('datacite')
        self.assertEqual(c.opener.open.call_count,1)

    @patch('scripts.literature.time.sleep')
    def test_bad_json_no_retry(self,sleep):
        r = MagicMock()
        r.__enter__.return_value.read.return_value = b'not JSON'
        c = self.client([r,response(PAYLOAD)])
        with self.assertRaises(ValueError):
            c.get('europepmc')
        self.assertEqual(c.opener.open.call_count,1)
        self.assertFalse(c.cache)

    @patch('scripts.literature.time.sleep')
    @patch('scripts.literature.build_opener')
    def test_legacy_crossref_also_retries(self, opener, sleep):
        opener.return_value.open.side_effect = [
            TimeoutError(),response({'status':'ok','message':{'DOI':'10.99999/fixture'}})]
        self.assertEqual(fetch_crossref('10.99999/fixture')['DOI'],'10.99999/fixture')
        self.assertEqual(opener.return_value.open.call_count,2)
