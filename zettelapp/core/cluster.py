"""Clustering notes by meaning: k-means and hierarchical (average linkage).

Notes are embedded with LSA (see SemanticIndex), so clusters group notes
that talk about related things even when they are not linked. Each cluster
is named by the terms that distinguish it from the rest of the vault.
"""

from __future__ import annotations

import math
import sys
from collections import defaultdict
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field

import numpy as np

from zettelapp.core.models import Note
from zettelapp.core.similarity import SemanticIndex
from zettelapp.core.textutil import tokenize

MAX_HIERARCHICAL = 4000  # the distance matrix is n x n


@dataclass
class Clustering:
    ids: list[str]
    labels: np.ndarray  # cluster number per note, 0 = largest cluster
    keywords: dict[int, list[str]]
    method: str
    k: int
    silhouette: float | None = None
    # Overlapping clusters: notes that sit between two clusters belong to both. A note's
    # main cluster is its label; these are the further ones (see overlapping_memberships).
    extra: dict[str, set[int]] = field(default_factory=dict)

    def label_of(self) -> dict[str, int]:
        return {note_id: int(c) for note_id, c in zip(self.ids, self.labels, strict=True)}


def _words(note: Note, kept: dict | None) -> list[str]:
    """The words of a note's title (counted twice) and text."""
    if kept is None:
        return tokenize(note.title) * 2 + tokenize(note.body)
    mark = (note.title, len(note.body), hash(note.body))
    made = kept.get(note.id)
    if made is None or made[0] != mark:
        words = tokenize(note.title) * 2 + tokenize(note.body)
        made = kept[note.id] = (mark, tuple(map(sys.intern, words)))
    return list(made[1])


def embed_notes(
    notes: Sequence[Note],
    dims: int = 48,
    ignore_tags: Collection[str] = (),
    kept: dict | None = None,
) -> tuple[SemanticIndex, np.ndarray]:
    """LSA embeddings of the notes' titles, text and tags (less *ignore_tags*). *kept*, a dict
    that stays between calls, saves splitting the unchanged notes into words again."""
    index = SemanticIndex(
        {n.id: _words(n, kept) + [t for t in n.tags if t not in ignore_tags] for n in notes},
        lsa_dims=dims,
    )
    if index.embeddings is not None:
        return index, index.embeddings
    # Too few notes for LSA: fall back to dense, normalised TF-IDF vectors.
    x = np.zeros((len(index), max(1, len(index.vocab))))
    for i, vec in enumerate(index.vectors):
        for term, w in vec.items():
            x[i, term] = w
    return index, x


def _kmeans_pp(x: np.ndarray, k: int, rng: np.random.Generator) -> np.ndarray:
    centers = [x[rng.integers(len(x))]]
    d2 = ((x - centers[0]) ** 2).sum(axis=1)
    for _ in range(1, k):
        total = d2.sum()
        idx = rng.choice(len(x), p=d2 / total) if total > 0 else rng.integers(len(x))
        centers.append(x[idx])
        d2 = np.minimum(d2, ((x - x[idx]) ** 2).sum(axis=1))
    return np.array(centers)


def kmeans(
    x: np.ndarray, k: int, n_init: int = 6, max_iter: int = 100, seed: int = 0
) -> tuple[np.ndarray, np.ndarray, float]:
    """Lloyd's algorithm with k-means++ seeding; returns (labels, centers, inertia)."""
    n = len(x)
    k = max(1, min(k, n))
    rng = np.random.default_rng(seed)
    sq = (x**2).sum(axis=1)
    best: tuple[np.ndarray, np.ndarray, float] | None = None
    for _ in range(n_init):
        centers = _kmeans_pp(x, k, rng)
        labels = np.zeros(n, dtype=int)
        for _ in range(max_iter):
            dist = sq[:, None] - 2 * x @ centers.T + (centers**2).sum(axis=1)[None, :]
            labels = dist.argmin(axis=1)
            new = centers.copy()
            for j in range(k):
                members = labels == j
                new[j] = x[members].mean(axis=0) if members.any() else x[rng.integers(n)]
            if np.allclose(new, centers):
                break
            centers = new
        dist = sq[:, None] - 2 * x @ centers.T + (centers**2).sum(axis=1)[None, :]
        inertia = float(np.maximum(dist[np.arange(n), labels], 0).sum())
        if best is None or inertia < best[2]:
            best = (labels, centers, inertia)
    assert best is not None  # n_init >= 1
    return best


def agglomerative(x: np.ndarray, k: int) -> np.ndarray:
    """Average-linkage clustering on cosine distance (nearest-neighbour chain, O(n^2))."""
    n = len(x)
    if k >= n:
        return np.arange(n)
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    unit = np.divide(x, norms, out=np.zeros_like(x), where=norms > 0)
    d = 1.0 - np.clip(unit @ unit.T, -1.0, 1.0)
    np.fill_diagonal(d, np.inf)
    size = np.ones(n)
    active = np.ones(n, dtype=bool)
    merges: list[tuple[float, int, int]] = []
    chain: list[int] = []
    remaining = n
    while remaining > 1:
        if not chain:
            chain.append(int(np.flatnonzero(active)[0]))
        a = chain[-1]
        row = d[a]
        b = int(np.argmin(row))
        if len(chain) > 1 and row[chain[-2]] <= row[b]:
            b = chain[-2]
        if len(chain) > 1 and b == chain[-2]:
            chain.pop()
            chain.pop()
            merges.append((float(d[a, b]), a, b))
            merged = (size[a] * d[a] + size[b] * d[b]) / (size[a] + size[b])  # Lance-Williams
            merged[a] = np.inf
            d[a, :] = merged
            d[:, a] = merged
            d[b, :] = np.inf
            d[:, b] = np.inf
            size[a] += size[b]
            active[b] = False
            remaining -= 1
        else:
            chain.append(b)
    # Average linkage is reducible, so sorting the chain's merges gives the dendrogram.
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for _, a, b in sorted(merges)[: n - k]:
        parent[find(b)] = find(a)
    roots = [find(i) for i in range(n)]
    _, labels = np.unique(roots, return_inverse=True)
    return labels


def silhouette(x: np.ndarray, labels: np.ndarray, sample: int = 1500, seed: int = 0) -> float:
    """Mean silhouette coefficient on cosine distance (sampled for large vaults)."""
    n = len(x)
    present = set(labels.tolist())
    if len(present) < 2 or n < 3:
        return 0.0
    rng = np.random.default_rng(seed)
    idx = rng.choice(n, size=min(sample, n), replace=False)
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    unit = np.divide(x, norms, out=np.zeros_like(x), where=norms > 0)
    d = 1.0 - unit[idx] @ unit.T
    # Each group's distances are summed for all the sampled notes at once. In rows of their
    # own (contiguous), numpy rounds them as it does one note's row.
    sizes = {c: int(np.count_nonzero(labels == c)) for c in present}
    sums = {c: np.ascontiguousarray(d[:, labels == c]).sum(axis=1) for c in present}
    means = {c: sums[c] / sizes[c] for c in present}
    scores = []
    for row, i in enumerate(idx):
        mine = labels[i].item()
        if sizes[mine] <= 1:
            scores.append(0.0)
            continue
        a = sums[mine][row] / (sizes[mine] - 1)
        b = min(means[c][row] for c in present if c != mine)
        scores.append((b - a) / max(a, b) if max(a, b) > 0 else 0.0)
    return float(np.mean(scores))


def _relabel_by_size(labels: np.ndarray) -> np.ndarray:
    values, counts = np.unique(labels, return_counts=True)
    order = values[np.argsort(-counts, kind="stable")]
    mapping = {int(old): new for new, old in enumerate(order)}
    return np.array([mapping[int(v)] for v in labels])


def _keywords(index: SemanticIndex, labels: np.ndarray, top: int = 4) -> dict[int, list[str]]:
    terms = {i: t for t, i in index.vocab.items()}
    total: dict[int, float] = {}
    for vec in index.vectors:
        for t, w in vec.items():
            total[t] = total.get(t, 0.0) + w
    n = max(1, len(index.vectors))
    out = {}
    for c in sorted(set(labels.tolist())):
        members = np.flatnonzero(labels == c)
        inside: dict[int, float] = {}
        for i in members:
            for t, w in index.vectors[i].items():
                inside[t] = inside.get(t, 0.0) + w
        m = len(members)
        # Distinctiveness: mean weight inside the cluster minus mean weight elsewhere.
        score = {t: w / m - (total[t] - w) / max(1, n - m) for t, w in inside.items()}
        out[c] = [terms[t] for t, _ in sorted(score.items(), key=lambda kv: -kv[1])[:top]]
    return out


def overlapping_memberships(
    x: np.ndarray, labels: np.ndarray, factor: float = 1.25
) -> dict[int, set[int]]:
    """Extra clusters for notes that sit between two clusters: every cluster whose
    centroid lies within *factor* of the distance to the note's nearest centroid. Row
    *i* of *x* is the note at *labels[i]*; the result maps its row to further clusters."""
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    unit = np.divide(x, norms, out=np.zeros_like(x), where=norms > 0)
    centers = []
    for c in sorted(set(labels.tolist())):
        members = unit[labels == c]
        center = members.mean(axis=0)
        norm = np.linalg.norm(center)
        centers.append(center / norm if norm else center)
    d = 1.0 - np.clip(unit @ np.array(centers).T, -1.0, 1.0)  # cosine to each centroid
    own = d[np.arange(len(x)), labels]
    extra: dict[int, set[int]] = defaultdict(set)
    for i in range(len(x)):
        for c in set(labels.tolist()):
            if c != labels[i] and d[i, c] <= factor * own[i]:
                extra[i].add(int(c))
    return extra


def cluster_notes(
    notes: Sequence[Note],
    method: str = "kmeans",
    k: int | None = None,
    seed: int = 0,
    ignore_tags: Collection[str] = (),
    overlap: bool = False,
) -> Clustering | None:
    """Cluster notes; *k* None picks the k with the best silhouette score. Tags in
    *ignore_tags* don't count (a #todo says nothing about what a note is about).
    With *overlap*, notes that sit between two clusters belong to both."""
    if len(notes) < 3:
        return None
    index, x = embed_notes(notes, ignore_tags=ignore_tags)
    if method == "hierarchical" and len(notes) > MAX_HIERARCHICAL:
        method = "kmeans"

    def run(kk: int) -> np.ndarray:
        if method == "hierarchical":
            return agglomerative(x, kk)
        return kmeans(x, kk, seed=seed)[0]

    best_score = None
    if k is None:
        best_labels: np.ndarray | None = None
        best_score = -2.0
        # sqrt(n/2) is the classic rule of thumb; search a little around it.
        k_max = max(2, min(12, round(math.sqrt(len(notes) / 2)) + 2, len(notes) - 1))
        for kk in range(2, k_max + 1):
            labels = run(kk)
            score = silhouette(x, labels, seed=seed)
            if score > best_score + 1e-9:
                best_labels, best_score, k = labels, score, kk
        assert best_labels is not None and k is not None  # the loop runs at least once
        labels = best_labels
    else:
        k = max(1, min(k, len(notes)))
        labels = run(k)
    labels = _relabel_by_size(labels)
    by_row = overlapping_memberships(x, labels) if overlap else {}
    return Clustering(
        list(index.ids),
        labels,
        _keywords(index, labels),
        method,
        int(k),
        best_score,
        {index.ids[i]: groups for i, groups in by_row.items()},
    )
