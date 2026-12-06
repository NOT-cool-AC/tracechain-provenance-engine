import json
import re
from typing import Dict
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode

SCHEMA_VERSION = 2
_TRACKING = re.compile(r"^(utm_.*|fbclid|gclid|igshid|mc_cid|mc_eid|ref|ref_src)$", re.I)


def normalize_url(url: str) -> str:
    """Same page -> same string (lowercase host, no www, no #fragment, no tracking params)."""
    url = (url or "").strip()
    if not url:
        return ""
    p = urlparse(url)
    host = p.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    query = sorted((k, v) for k, v in parse_qsl(p.query) if not _TRACKING.match(k))
    path = p.path.rstrip("/") or "/"
    return urlunparse((p.scheme.lower(), host, path, "", urlencode(query), ""))


class ContentCanonicalizer:
    """Builds the exact text that gets hashed. Only STABLE facts go in."""

    @staticmethod
    def canonicalize(metadata: Dict[str, str], image_sha256: str,
                     image_phash: str, image_source: str) -> str:
        payload = {
            "schema": SCHEMA_VERSION,
            "url": normalize_url(metadata.get("url", "")),
            "image_sha256": image_sha256,
            "image_phash": image_phash,
            "image_source": image_source,  # "original" or "thumbnail"
        }
        return json.dumps(payload, sort_keys=True, separators=(",", ":"))
