import io
import unittest
from email.message import Message
from urllib.error import HTTPError, URLError
from unittest.mock import patch

from tools import auren_discovery


class DiscoveryRetryTests(unittest.TestCase):
    def response(self, payload=b'{"ok": true}'):
        return io.BytesIO(payload)

    def http_error(self, code, retry_after=None):
        headers = Message()
        if retry_after is not None:
            headers["Retry-After"] = str(retry_after)
        return HTTPError("https://provider.example/api", code, "test", headers, io.BytesIO(b""))

    @patch("tools.auren_discovery.time.sleep")
    @patch("tools.auren_discovery.urllib.request.urlopen")
    def test_retries_transient_server_error_then_succeeds(self, urlopen, sleep):
        urlopen.side_effect = [self.http_error(503), self.response()]
        result = auren_discovery.get_json("https://provider.example/api", 5)
        self.assertEqual(result, {"ok": True})
        self.assertEqual(urlopen.call_count, 2)
        sleep.assert_called_once_with(1)

    @patch("tools.auren_discovery.time.sleep")
    @patch("tools.auren_discovery.urllib.request.urlopen")
    def test_honors_but_caps_numeric_retry_after(self, urlopen, sleep):
        urlopen.side_effect = [self.http_error(429, "999"), self.response()]
        result = auren_discovery.get_json("https://provider.example/api", 5)
        self.assertEqual(result, {"ok": True})
        sleep.assert_called_once_with(10.0)

    @patch("tools.auren_discovery.time.sleep")
    @patch("tools.auren_discovery.urllib.request.urlopen")
    def test_does_not_retry_non_transient_client_error(self, urlopen, sleep):
        urlopen.side_effect = self.http_error(400)
        with self.assertRaises(HTTPError):
            auren_discovery.get_json("https://provider.example/api", 5)
        self.assertEqual(urlopen.call_count, 1)
        sleep.assert_not_called()

    @patch("tools.auren_discovery.time.sleep")
    @patch("tools.auren_discovery.urllib.request.urlopen")
    def test_retries_temporary_network_error(self, urlopen, sleep):
        urlopen.side_effect = [URLError("temporary network failure"), self.response()]
        result = auren_discovery.get_json("https://provider.example/api", 5)
        self.assertEqual(result, {"ok": True})
        self.assertEqual(urlopen.call_count, 2)
        sleep.assert_called_once_with(1)

    @patch("tools.auren_discovery.time.sleep")
    @patch("tools.auren_discovery.urllib.request.urlopen")
    def test_stops_after_bounded_retry_budget(self, urlopen, sleep):
        urlopen.side_effect = self.http_error(503)
        with self.assertRaises(HTTPError):
            auren_discovery.get_json("https://provider.example/api", 5, retries=2)
        self.assertEqual(urlopen.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    def test_rejects_unbounded_retry_configuration(self):
        for retries in (-1, 4, 100):
            with self.subTest(retries=retries):
                with self.assertRaises(ValueError):
                    auren_discovery.get_json("https://provider.example/api", 5, retries=retries)


if __name__ == "__main__":
    unittest.main()
