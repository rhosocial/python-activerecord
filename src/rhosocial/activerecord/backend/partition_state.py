# src/rhosocial/activerecord/backend/partition_state.py
"""Compatibility alias for the canonical suggestion value-state vocabulary.

The value states are declared once, in
:mod:`rhosocial.activerecord.backend.suggestion.definitions.state`. This module
keeps the historical import path working without introducing a second
vocabulary.
"""

from .suggestion.definitions.state import SuggestionValueState as PartitionSuggestionState

__all__ = ["PartitionSuggestionState"]
