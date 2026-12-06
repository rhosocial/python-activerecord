# src/rhosocial/activerecord/backend/suggestion/definitions/state.py
"""Canonical answer vocabulary shared by suggestion families.

Two questions are deliberately kept apart:

* what the *value* carries -- ``SuggestionValueState``;
* what the *answer* is -- ``SuggestionAnswerStatus``.

``refused`` is not a value state: a refusal is an ``absent`` value whose
``alternatives`` explain what the caller can do instead. The structural
"no protocol" case belongs to the resolution layer and is never a value.
"""

from enum import Enum


class SuggestionValueState(str, Enum):
    """What a suggestion value itself carries."""

    __str__ = str.__str__

    #: The value carries an executable payload.
    VALUED = "valued"
    #: The work is carried out elsewhere; nothing may be appended.
    ABSORBED = "absorbed"
    #: This decision point has no suggested action.
    ABSENT = "absent"


class SuggestionAnswerStatus(str, Enum):
    """Whether the decision point was answered or refused."""

    __str__ = str.__str__

    SATISFIED = "satisfied"
    REFUSED = "refused"


__all__ = ["SuggestionValueState", "SuggestionAnswerStatus"]
