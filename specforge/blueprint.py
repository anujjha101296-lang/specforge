"""Blueprint model: a parametric generator for one family of feature tasks.

A blueprint never edits the repository directly. It declares
  * anchored edits (exact snippets that must occur exactly once at the base commit),
  * an instruction template, and
  * a feature-test template,
all rendered from the same knob dictionary, so spec, reference patch and tests
cannot drift apart. The pipeline mines the repo to prove every anchor applies and
that the feature does not already exist upstream before anything is generated.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Edit:
    path: str  # relative to repo root
    anchor: str  # exact text that must appear exactly once
    mode: str  # "after" | "before" | "replace"
    code: str


@dataclass
class Blueprint:
    family: str  # stable family id, e.g. "duration-type"
    title: str
    subsystem: str  # click module / area touched
    interaction: str  # how a user meets the feature (parse, help, dispatch, ...)
    absent_patterns: list[str]  # regexes that must NOT match upstream src
    knob_space: dict[str, list] = field(default_factory=dict)

    # -- to be provided by subclasses -------------------------------------------------
    def instruction(self, k: dict) -> str:  # pragma: no cover - abstract
        raise NotImplementedError

    def edits(self, k: dict) -> list[Edit]:  # pragma: no cover - abstract
        raise NotImplementedError

    def tests(self, k: dict) -> str:  # pragma: no cover - abstract
        raise NotImplementedError

    # -- shared --------------------------------------------------------------------------
    def knobs(self, seed: int) -> dict:
        """Deterministically pick one value per knob from the seed."""
        rng = random.Random(f"{self.family}:{seed}")
        return {name: rng.choice(values) for name, values in sorted(self.knob_space.items())}

    def variant_count(self) -> int:
        n = 1
        for values in self.knob_space.values():
            n *= len(values)
        return n

    def task_id(self, k: dict, seed: int) -> str:
        return f"click-{self.family}-s{seed}"
