"""Variation audit: pairwise TF-IDF cosine similarity of instructions, patches and tests.

Pure python (no sklearn) so it runs anywhere. Lower = more different.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from itertools import combinations

TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")


def _vectors(docs: dict[str, str]) -> dict[str, dict[str, float]]:
    tokens = {k: Counter(t.lower() for t in TOKEN.findall(v)) for k, v in docs.items()}
    df = Counter()
    for c in tokens.values():
        df.update(set(c))
    n = len(docs)
    vecs = {}
    for k, c in tokens.items():
        vecs[k] = {t: (1 + math.log(f)) * math.log((1 + n) / (1 + df[t]) + 1) for t, f in c.items()}
    return vecs


def _cos(a: dict[str, float], b: dict[str, float]) -> float:
    dot = sum(v * b.get(t, 0.0) for t, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def pairwise(docs: dict[str, str]) -> dict:
    vecs = _vectors(docs)
    pairs = {f"{a} | {b}": round(_cos(vecs[a], vecs[b]), 3) for a, b in combinations(sorted(docs), 2)}
    values = list(pairs.values()) or [0.0]
    return {"max": max(values), "mean": round(sum(values) / len(values), 3), "pairs": pairs}


def similarity_matrix(instructions: dict, patches: dict, tests: dict) -> dict:
    def changed(p: str) -> str:
        return "\n".join(l[1:] for l in p.splitlines() if l.startswith("+") and not l.startswith("+++"))

    return {
        "instruction_cosine": pairwise(instructions),
        "patch_cosine": pairwise({k: changed(v) for k, v in patches.items()}),
        "test_cosine": pairwise(tests),
    }
