"""Conservative identifiers for AUREN research-record deduplication.

DOI names are ASCII case-insensitive. Ordinary URL paths and queries are
case-sensitive/semantically significant and are therefore preserved.
"""
import hashlib
import re
from urllib.parse import urlsplit, urlunsplit

_DOI_PREFIX = re.compile(r"^(?:doi\s*:\s*|https?://(?:dx\.)?doi\.org/)", re.IGNORECASE)
_DOI_VALID = re.compile(r"^10\.\d{4,9}/\S+$")

def normalize_doi(value):
    if not value:
        return ""
    doi = _DOI_PREFIX.sub("", str(value).strip(), count=1).strip()
    if not _DOI_VALID.fullmatch(doi):
        return ""
    # DOI comparison is ASCII case-insensitive; do not Unicode-casefold.
    return doi.translate(str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                                       "abcdefghijklmnopqrstuvwxyz"))

def normalize_url(value):
    if not value:
        return ""
    raw = str(value).strip()
    try:
        parts = urlsplit(raw)
        if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
            return raw
        scheme = parts.scheme.lower()
        host = parts.hostname.lower()
        if ":" in host and not host.startswith("["):
            host = "[" + host + "]"
        port = parts.port
        netloc = host
        if port and not ((scheme == "http" and port == 80) or
                         (scheme == "https" and port == 443)):
            netloc += ":" + str(port)
        if parts.username or parts.password:
            # Preserve userinfo rather than silently discarding identity data.
            userinfo = parts.netloc.rsplit("@", 1)[0]
            netloc = userinfo + "@" + netloc
        return urlunsplit((scheme, netloc, parts.path, parts.query, parts.fragment))
    except ValueError:
        return raw

def canonical_identifier(doi=None, url=None):
    normalized_doi = normalize_doi(doi)
    if normalized_doi:
        return "doi:" + normalized_doi
    normalized_url = normalize_url(url)
    return "url:" + normalized_url if normalized_url else ""

def fingerprint(doi=None, url=None):
    canonical = canonical_identifier(doi=doi, url=url)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest() if canonical else ""
