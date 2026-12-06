"""Blueprint catalog. Each entry is a parametric generator for one feature family."""

from .aliases import AliasesBlueprint
from .duration import DurationBlueprint
from .examples import ExamplesBlueprint
from .exclusive import ExclusiveBlueprint
from .prompt_attempts import PromptAttemptsBlueprint

CATALOG = [
    DurationBlueprint(),
    ExclusiveBlueprint(),
    AliasesBlueprint(),
    ExamplesBlueprint(),
    PromptAttemptsBlueprint(),
]

BY_FAMILY = {bp.family: bp for bp in CATALOG}
