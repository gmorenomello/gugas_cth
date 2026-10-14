import zlib

import numpy as np


class FakeEmbedder:
    """Stands in for the bundled model: a bag of hashed words, so shared words mean nearness."""

    def passages(self, texts: list[str]) -> np.ndarray:
        return np.array([self.query(text) for text in texts])

    def query(self, text: str) -> np.ndarray:
        vector = np.zeros(64, dtype=np.float32)
        for word in text.casefold().split():
            vector[zlib.crc32(word.encode()) % 64] += 1
        return vector
