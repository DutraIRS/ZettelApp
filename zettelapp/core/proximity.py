"""How close notes are to one note: by meaning (LSA) or by links."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Sequence

import numpy as np

from zettelapp.core.cluster import embed_notes
from zettelapp.core.graph import adjacency
from zettelapp.core.models import Link, Note
from zettelapp.core.textutil import tokenize


class MeaningIndex:
    """LSA embeddings of a set of notes, built once and asked about any of them."""

    # What a search keeps: the notes at least half as close as the best, and none closer than
    # the floor. LSA's cosines run high in a small vault (few dimensions) and low in a big one,
    # so the cut is relative; the floor keeps what is merely unrelated out.
    SEARCH_SHARE = 0.5
    SEARCH_FLOOR = 0.2
    SEARCH_HITS = 30

    def __init__(self, notes: Sequence[Note], kept: dict | None = None):
        """*kept* is embed_notes()'s memory of the notes' words between builds."""
        self.position = {n.id: i for i, n in enumerate(notes)}
        self.index = None
        if len(notes) >= 2:
            self.index, self.vectors = embed_notes(notes, kept=kept)
        else:
            self.vectors = np.zeros((len(notes), 1))
        norms = np.linalg.norm(self.vectors, axis=1, keepdims=True)
        self.vectors = np.divide(
            self.vectors, norms, out=np.zeros_like(self.vectors), where=norms > 0
        )

    def closeness(self, note_id: str) -> dict[str, float]:
        """Cosine similarity of every note to *note_id* (empty if it isn't indexed)."""
        row = self.position.get(note_id)
        if row is None:
            return {}
        scores = self.vectors @ self.vectors[row]
        return {i: float(scores[p]) for i, p in self.position.items()}

    def search(self, words: str) -> dict[str, float]:
        """The notes closest in meaning to a search, for its semantic signal where there is no
        language model (Android): words the notes never use find nothing."""
        lsa = None
        if self.index is not None:
            lsa = self.index.lsa_all(self.index.vectorize(tokenize(words)))
        if lsa is None or not lsa.size:
            return {}
        cutoff = max(self.SEARCH_FLOOR, float(lsa.max()) * self.SEARCH_SHARE)
        hits = sorted(zip(lsa.tolist(), self.index.ids, strict=True), reverse=True)
        return {i: s for s, i in hits[: self.SEARCH_HITS] if s >= cutoff}


def link_closeness(note_id: str, links: Iterable[Link]) -> dict[str, float]:
    """Notes reachable from *note_id* through links (either direction), scored so that
    fewer links away is higher: 1 for the note itself, 1/2 one link away, 1/3 two away..."""
    adj = adjacency(links)
    distance = {note_id: 0}
    queue = deque([note_id])
    while queue:
        here = queue.popleft()
        for other in adj.get(here, ()):
            if other not in distance:
                distance[other] = distance[here] + 1
                queue.append(other)
    return {i: 1.0 / (d + 1) for i, d in distance.items()}
