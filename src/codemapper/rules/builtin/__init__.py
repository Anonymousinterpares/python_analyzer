from typing import Any

from codemapper.rules.builtin.cm001_missing_else import CM001MissingElseRule
from codemapper.rules.builtin.cm002_bare_except import CM002BareExceptRule
from codemapper.rules.builtin.cm003_unguarded_none import CM003UnguardedNoneRule

ALL_RULES: list[Any] = [
    CM001MissingElseRule,
    CM002BareExceptRule,
    CM003UnguardedNoneRule
]
