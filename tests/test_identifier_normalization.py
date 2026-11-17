import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("auren_identity", ROOT / "tools" / "auren_identity.py")
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)

class IdentifierNormalizationTests(unittest.TestCase):
    def test_doi_resolver_prefix_and_ascii_case_are_equivalent(self):
        values = ["10.1234/ABC", "doi:10.1234/abc", "https://doi.org/10.1234/AbC",
                  "http://dx.doi.org/10.1234/abc"]
        self.assertEqual({MOD.canonical_identifier(doi=x) for x in values},
                         {"doi:10.1234/abc"})

    def test_invalid_doi_falls_back_to_url(self):
        self.assertEqual(MOD.canonical_identifier(doi="not-a-doi", url="https://Example.org/A"),
                         "url:https://example.org/A")

    def test_url_host_normalizes_but_path_case_is_preserved(self):
        self.assertEqual(MOD.canonical_identifier(url="HTTPS://Example.ORG/Path"),
                         "url:https://example.org/Path")
        self.assertNotEqual(MOD.fingerprint(url="https://example.org/Path"),
                            MOD.fingerprint(url="https://example.org/path"))

    def test_url_query_is_preserved(self):
        self.assertNotEqual(MOD.fingerprint(url="https://example.org/p?a=1"),
                            MOD.fingerprint(url="https://example.org/p?a=2"))


    def test_non_ascii_doi_characters_are_not_unicode_casefolded(self):
        upper = MOD.canonical_identifier(doi="10.1234/ÄBC")
        lower = MOD.canonical_identifier(doi="10.1234/äbc")
        self.assertNotEqual(upper, lower)

    def test_empty_identifier_has_no_fingerprint(self):
        self.assertEqual(MOD.fingerprint(), "")

if __name__ == "__main__":
    unittest.main()
