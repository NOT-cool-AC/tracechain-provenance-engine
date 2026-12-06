import os, tempfile
import numpy as np
from PIL import Image
from src.crypto.hashing import Hasher
from src.content.canonicalizer import ContentCanonicalizer, normalize_url


def _img(path, seed, size=(256, 256)):
    rng = np.random.default_rng(seed)
    small = rng.integers(0, 255, (16, 16, 3), dtype=np.uint8)
    Image.fromarray(small).resize(size, Image.BICUBIC).save(path)


def test_url_normalization():
    a = normalize_url("https://www.Site.com/a/b/?utm_source=x&id=7#top")
    b = normalize_url("https://site.com/a/b?id=7")
    assert a == b


def test_title_does_not_change_fingerprint():
    meta1 = {"url": "https://site.com/p", "title": "Old title"}
    meta2 = {"url": "https://site.com/p", "title": "New title"}
    c1 = ContentCanonicalizer.canonicalize(meta1, "aa", "bb", "original")
    c2 = ContentCanonicalizer.canonicalize(meta2, "aa", "bb", "original")
    assert Hasher.hash_string(c1) == Hasher.hash_string(c2)


def test_image_source_changes_fingerprint():
    m = {"url": "https://site.com/p"}
    a = ContentCanonicalizer.canonicalize(m, "aa", "bb", "original")
    b = ContentCanonicalizer.canonicalize(m, "aa", "bb", "thumbnail")
    assert a != b


def test_phash_survives_resize_but_not_different_image():
    d = tempfile.mkdtemp()
    p1, p2, p3 = (os.path.join(d, n) for n in ("a.png", "b.png", "c.png"))
    _img(p1, seed=1, size=(256, 256))
    _img(p2, seed=1, size=(128, 128))   # same picture, smaller
    _img(p3, seed=2, size=(256, 256))   # different picture
    assert Hasher.hash_file(p1) != Hasher.hash_file(p2)            # exact hash breaks
    assert Hasher.hamming(Hasher.perceptual_hash(p1), Hasher.perceptual_hash(p2)) <= 6
    assert Hasher.hamming(Hasher.perceptual_hash(p1), Hasher.perceptual_hash(p3)) > 12
