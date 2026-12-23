"""What the graph view shows, without drawing it: the tag filter and the notes' groups (by tag
or by cluster). The desktop's graph page and the Android app share these."""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection

from zettelapp.i18n import _, n_

MAX_GROUP_COLORS = 8  # categorical palette size; further groups fold into "Other"


def tag_shown(note, hidden: set[str], any_rule: bool) -> bool:
    """The graph's tag filter: unticking a tag hides notes that have it (default), or — when
    the checkbox says so — only notes whose EVERY tag is unticked."""
    hit = hidden.intersection(note.tags)
    if any_rule:
        return not hit
    return not note.tags or not set(note.tags) <= hidden


def tag_stand_ins(ids: list[str], notes: dict, ontology, ungrouped: Collection[str]) -> dict:
    """The tag whose group each of the notes' tags sits in: its root tag in the ontology, or
    its synonyms' first name. An *ungrouped* tag has no group, neither its own nor for the
    tags under it."""
    tags = {t for i in ids for t in notes[i].tags if t not in ungrouped}
    return {t: ontology.canonical(t, ungrouped) for t in tags}


def tag_groups(ids: list[str], notes: dict, canon: dict, overlap: bool):
    """Groups by tag, as *canon* (from tag_stand_ins) joins them: each note in its most common
    tag's group (and, with overlap, in every tag group it has). Returns group_of, names,
    quality, extras."""
    group_of: dict[str, int | None] = {}
    extras: dict[str, set[int]] = {}
    counts = Counter(canon[t] for i in ids for t in notes[i].tags if t in canon)
    top = [t for t, _unused in counts.most_common()]
    rank = {t: r for r, t in enumerate(top)}
    for i in ids:
        groups = sorted(
            rank[canon[t]] for t in set(notes[i].tags) if t in canon and canon[t] in rank
        )
        group_of[i] = groups[0] if groups else None
        if overlap and len(groups) > 1:
            extras[i] = set(groups[1:])  # a note joins every tag group it has
    names = [f"#{t}" for t in top]
    quality = _("Each note takes the colour of its most common tag.")
    if any(stand_in != tag for tag, stand_in in canon.items()):
        quality += " " + _("Tags related as synonyms or as child and parent share a group.")
    return group_of, names, quality, extras


def _cluster_name(n: int, keywords: list[str]) -> str:
    """A cluster's name: its number, and its keywords when it has any."""
    if not keywords:
        return _("Cluster {n}").format(n=n)
    return _("Cluster {n}: {keywords}").format(n=n, keywords=", ".join(keywords))


def cluster_groups(ids: list[str], cluster_result):
    """Groups from clustering, named by their keywords. Returns group_of, names, quality,
    extras."""
    extras = cluster_result.extra
    label_of = cluster_result.label_of()
    group_of = {i: label_of.get(i) for i in ids}
    names = [
        _cluster_name(c + 1, cluster_result.keywords.get(c, [])[:3])
        for c in range(cluster_result.k)
    ]
    k = cluster_result.k
    quality = (
        n_(
            "{n} cluster by k-means clustering of LSA embeddings.",
            "{n} clusters by k-means clustering of LSA embeddings.",
            k,
        )
        if cluster_result.method == "kmeans"
        else n_(
            "{n} cluster by average-linkage hierarchical clustering of LSA embeddings.",
            "{n} clusters by average-linkage hierarchical clustering of LSA embeddings.",
            k,
        )
    ).format(n=k)
    if cluster_result.silhouette is not None:
        quality += " " + _("Silhouette score {score} (higher is better, max 1).").format(
            score=f"{cluster_result.silhouette:.2f}"
        )
    return group_of, names, quality, extras
