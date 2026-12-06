import hashlib
import os
from PIL import Image


class Hasher:
    """SHA-256 for exact matching, dHash for 'looks-the-same' matching."""

    @staticmethod
    def hash_file(filepath: str) -> str:
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Cannot hash missing file: {filepath}")
        h = hashlib.sha256()
        with open(filepath, "rb") as f:
            for block in iter(lambda: f.read(65536), b""):
                h.update(block)
        return h.hexdigest()

    @staticmethod
    def hash_string(data: str) -> str:
        return hashlib.sha256(data.encode("utf-8")).hexdigest()

    @staticmethod
    def perceptual_hash(filepath: str, size: int = 8) -> str:
        """64-bit difference hash: shrink to 9x8 grayscale, compare neighbouring pixels."""
        with Image.open(filepath) as im:
            px = list(im.convert("L").resize((size + 1, size), Image.LANCZOS).tobytes())
        bits = 0
        for row in range(size):
            for col in range(size):
                i = row * (size + 1) + col
                bits = (bits << 1) | (px[i] > px[i + 1])
        return f"{bits:0{size * size // 4}x}"

    @staticmethod
    def hamming(hash_a: str, hash_b: str) -> int:
        """Number of differing bits. 0-5 usually means the same picture."""
        return bin(int(hash_a, 16) ^ int(hash_b, 16)).count("1")
