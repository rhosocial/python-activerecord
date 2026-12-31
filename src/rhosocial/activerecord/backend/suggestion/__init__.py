# src/rhosocial/activerecord/backend/suggestion/__init__.py
"""Backend suggestions.

The two halves live in sibling packages:

* ``backend.suggestion.protocols`` -- the ``*SuggestionSupport`` interfaces
  (core declares only these; concrete backends implement them).
* ``backend.suggestion.definitions`` -- one frozen dataclass per ``suggest_*``
  method, describing the shape of a backend's answer.

A suggestion is a complete decision returned as a value. There is no formatter
layer here: consumers read the value's fields -- or a pure derived accessor on
the value, such as ``is_actionable`` -- and never re-derive an answer the value
already states.

A backend without a decision point is a structural skip: the resolution helper
answers ``implemented=False`` with no value. It is never spelled as an
``absent`` answer.

Suggestion protocols are synchronous by contract: a suggestion is a decision,
not I/O. Sync/async parity belongs to the execution and migration layers, which
call the same synchronous suggestion methods.
"""

from .definitions import *  # noqa: F401,F403
from .change_point_resolution import resolve_change_point  # noqa: F401
from .efficiency_resolution import (  # noqa: F401
    resolve_batch_limits,
    resolve_isolation_levels,
    resolve_string_concatenation,
)
from .explain_format_resolution import resolve_explain_format_suggestion  # noqa: F401
from .upsert_resolution import resolve_upsert, UpsertResolution  # noqa: F401
from .generated_key_resolution import resolve_generated_key_suggestion  # noqa: F401
from .index_type_resolution import resolve_index_types  # noqa: F401
from .partition_resolution import (  # noqa: F401
    partition_suggestion_operations,
    resolve_partition_suggestion,
)
from .table_lifecycle_resolution import (  # noqa: F401
    resolve_alter_suggestion,
    resolve_table_suggestion,
)
from .table_options_resolution import (  # noqa: F401
    resolve_create_table_layout_suggestion,
    resolve_storage_engine_suggestion,
    resolve_text_encoding_suggestion,
)
from .type_resolution import (  # noqa: F401
    resolve_column_types,
    resolve_data_adapters,
    resolve_data_types,
    resolve_functions,
    resolve_specific_column_types,
    resolve_specific_data_adapters,
    resolve_specific_data_types,
    resolve_substitute_types,
)
from .protocols import (  # noqa: F401
    DMLReturningSuggestionSupport,
    DataCopySuggestionSupport,
    TableReshapeSuggestionSupport,
    TableSwapSuggestionSupport,
    UpsertSuggestionSupport,
)
