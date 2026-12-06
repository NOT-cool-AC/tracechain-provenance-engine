import urllib.parse
from typing import Dict, Any
from src.content.canonicalizer import normalize_url


class ContentExtractor:
    """Reads display info from a matched result. Title is for humans only; it is NOT hashed."""

    @staticmethod
    def extract_metadata(match: Dict[str, Any]) -> Dict[str, str]:
        url = normalize_url(match.get("source_url", ""))
        host = urllib.parse.urlparse(url).netloc
        platform = host.split(".")[0] if host else "unknown"
        return {
            "title": " ".join(match.get("title", "Untitled").split()),
            "url": url,
            "platform": platform,
            "image_url": match.get("image_url", "").strip(),
            "image_source": match.get("image_source", "unknown"),
        }
