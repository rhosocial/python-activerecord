# src/rhosocial/activerecord/backend/suggestion/__init__.py
"""Backend suggestions.

The two halves live in sibling packages:

* ``backend.suggestion.protocols`` -- the ``*SuggestionSupport`` interfaces
  (core declares only these; concrete backends implement them).
* ``backend.suggestion.definitions`` -- one frozen dataclass per ``suggest_*``
  method, describing the shape of a backend's answer.

A suggestion is a complete decision returned as a value. There is no renderer
layer here: consumers read the value's fields -- or a pure derived accessor on
the value, such as ``is_immediate`` -- and never re-derive an answer the value
already states.

Suggestion protocols are synchronous by contract: a suggestion is a decision,
not I/O. Sync/async parity belongs to the execution and migration layers, which
call the same synchronous suggestion methods.
"""

from .definitions import *  # noqa: F401,F403
from .explain_format_resolution import resolve_explain_format_suggestion  # noqa: F401
from .partition_resolution import resolve_partition_suggestion  # noqa: F401
from .table_lifecycle_resolution import (  # noqa: F401
    resolve_alter_suggestion,
    resolve_table_suggestion,
)
from .protocols import (  # noqa: F401
    DMLReturningSuggestionSupport,
    DataCopySuggestionSupport,
    TableReshapeSuggestionSupport,
    TableSwapSuggestionSupport,
)
