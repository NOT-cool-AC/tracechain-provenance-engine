import json
import os
import urllib.request
from typing import Any, Dict, List

from serpapi import GoogleSearch
from config import Config

MAX_BYTES = 10 * 1024 * 1024  # 10 MB cap per image
UA = {"User-Agent": "Mozilla/5.0 (compatible; TraceChain/2.0)"}


class LensSearch:
    """Google Lens search through SerpApi, plus safe candidate downloads."""

    def __init__(self, candidates_dir: str = os.path.join("data", "candidates")):
        self.api_key = Config.SERPAPI_KEY
        self.candidates_dir = candidates_dir
        os.makedirs(candidates_dir, exist_ok=True)

    def upload_image(self, image_path: str) -> str:
        url = "https://serpapi.com/image"
        boundary = "----TraceChainBoundary"
        with open(image_path, "rb") as f:
            data = f.read()
        body = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"api_key\"\r\n\r\n{self.api_key}\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"image.jpg\"\r\n"
            f"Content-Type: image/jpeg\r\n\r\n"
        ).encode() + data + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(url, data=body)
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.loads(r.read().decode())
        if "image_id" not in res:
            raise ValueError(f"SerpApi upload failed: {res}")
        return res["image_id"]

    def search(self, image_path: str) -> Dict[str, Any]:
        image_id = self.upload_image(image_path)
        results = GoogleSearch({
            "engine": "google_lens", "image_id": image_id,
            "api_key": self.api_key, "hl": "en",
        }).get_dict()
        if "error" in results:
            raise RuntimeError(f"SerpApi error: {results['error']}")
        return results

    def extract_candidates(self, results: Dict[str, Any], limit: int = 5) -> List[Dict[str, Any]]:
        """Keep BOTH the full-size URL and the thumbnail URL."""
        out = []
        for i, m in enumerate(results.get("visual_matches", [])[:limit]):
            original, thumb = m.get("original"), m.get("thumbnail")
            if not (original or thumb):
                continue
            out.append({
                "index": i + 1,
                "title": m.get("title", "Untitled Match"),
                "source_url": m.get("link", ""),
                "original_url": original,
                "thumbnail_url": thumb,
                "image_url": None,
                "image_source": None,
                "local_path": None,
            })
        return out

    def _fetch(self, url: str, path: str) -> bool:
        """Download one image. Reject non-images and files over MAX_BYTES."""
        if not url or not url.lower().startswith(("http://", "https://")):
            return False
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=15) as r:
            if not r.headers.get("Content-Type", "").lower().startswith("image/"):
                return False
            data = r.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES or not data:
            return False
        with open(path, "wb") as f:
            f.write(data)
        return True

    def download_candidates(self, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Try the original first, fall back to the thumbnail, and record which one worked."""
        done = []
        for c in candidates:
            path = os.path.join(self.candidates_dir, f"candidate_{c['index']}.jpg")
            for kind, url in (("original", c["original_url"]), ("thumbnail", c["thumbnail_url"])):
                try:
                    if self._fetch(url, path):
                        c.update(image_url=url, image_source=kind, local_path=path)
                        done.append(c)
                        print(f"  ✓ Candidate [{c['index']}] downloaded ({kind})")
                        break
                except Exception as e:
                    print(f"  ✗ Candidate [{c['index']}] {kind} failed: {e}")
            else:
                print(f"  ✗ Candidate [{c['index']}] skipped: no usable image")
        return done
