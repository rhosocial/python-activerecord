# src/rhosocial/activerecord/backend/suggestion/definitions/generated_key.py
"""Request and value definitions for the generated-key suggestion.

The suggestion answers one question: *how should this dialect declare and
supply a database-generated key?* The request carries the caller's facts and
any explicit preference; the answer carries the mechanism the dialect can
honour, the options that survived, and -- when the preference cannot be
honoured -- the alternatives rather than a silent substitution.

Version, connection and SQL text stay out of the request: version lives on the
dialect (``self``), the connection belongs to the backend, and the suggestion
layer never formats SQL. ``default_type`` is a fact to inspect, never to
format: the suggestion must not call ``to_sql()`` on it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Dict, Mapping, Optional, Tuple

from .property import SuggestionPropertyReport
from .state import SuggestionAnswerStatus, SuggestionValueState

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.bases.bases import BaseExpression
    from ...expression.types import DataType


class GeneratedKeyPreference(str, Enum):
    """Which mechanism the caller asks for.

    ``ANY`` asks the dialect for its documented default. The named members ask
    for one mechanism specifically: a dialect that cannot express it answers
    with a refusal and ``alternatives`` instead of quietly choosing another
    mechanism.
    """

    __str__ = str.__str__

    ANY = "any"
    AUTO_INCREMENT = "auto_increment"
    IDENTITY = "identity"
    SERIAL = "serial"
    SEQUENCE = "sequence"


class GeneratedMechanism(str, Enum):
    """The mechanism a dialect actually uses (or reports as unavailable)."""

    __str__ = str.__str__

    AUTO_INCREMENT = "auto_increment"
    IDENTITY = "identity"
    SERIAL = "serial"
    SEQUENCE = "sequence"
    CLIENT = "client"
    NONE = "none"


class GeneratedKeyOrigin(str, Enum):
    """Where the answered mechanism comes from."""

    __str__ = str.__str__

    NATIVE = "native"
    EMULATED = "emulated"
    ABSENT = "absent"


class GeneratedKeyAction(str, Enum):
    """What the declaration should do with the column."""

    __str__ = str.__str__

    GENERATE = "generate"
    EMBED_IN_TYPE = "embedded-in-type"
    NO_ACTION = "no-action"
    UNSUPPORTED = "unsupported"


class GeneratedKeyOption(str, Enum):
    """One option a caller can request on a generated key."""

    __str__ = str.__str__

    GENERATION = "generation"
    START = "start"
    INCREMENT = "increment"
    MINVALUE = "minvalue"
    MAXVALUE = "maxvalue"
    CYCLE = "cycle"


class GeneratedKeyGeneration(str, Enum):
    """The identity generation mode."""

    __str__ = str.__str__

    ALWAYS = "ALWAYS"
    BY_DEFAULT = "BY DEFAULT"


class GeneratedKeyProperty(str, Enum):
    """A property the caller may ask the answer to report on."""

    __str__ = str.__str__

    PREFERENCE = "preference"
    OPTIONS = "options"
    SEQUENCE = "sequence"
    STORAGE_TYPE = "storage_type"


@dataclass(frozen=True)
class GeneratedKeyOptions:
    """The options the caller asked for, independent of any mechanism's grammar."""

    generation: GeneratedKeyGeneration = GeneratedKeyGeneration.BY_DEFAULT
    start: Optional[int] = None
    increment: Optional[int] = None
    minvalue: Optional[int] = None
    maxvalue: Optional[int] = None
    cycle: Optional[bool] = None

    def __post_init__(self) -> None:
        """Accept the historical string spelling and reject an unknown mode."""
        if isinstance(self.generation, str) and not isinstance(
            self.generation, GeneratedKeyGeneration
        ):
            object.__setattr__(
                self, "generation", GeneratedKeyGeneration(self.generation.upper())
            )
        if not isinstance(self.generation, GeneratedKeyGeneration):
            raise ValueError(
                f"generation must be a GeneratedKeyGeneration, got {self.generation!r}"
            )
        for name, value in (
            ("start", self.start),
            ("increment", self.increment),
            ("minvalue", self.minvalue),
            ("maxvalue", self.maxvalue),
        ):
            if value is not None and not isinstance(value, int):
                raise TypeError(f"{name} must be an int or None, got {value!r}")
        if self.cycle is not None and not isinstance(self.cycle, bool):
            raise TypeError(f"cycle must be a bool or None, got {self.cycle!r}")

    @property
    def generation_mode(self) -> str:
        """The normalised generation mode, as the clause grammar spells it."""
        return self.generation.value

    def requested(self) -> Tuple[Tuple[GeneratedKeyOption, object], ...]:
        """The options that were actually asked for, in a fixed order."""
        pairs = []
        if self.generation is not GeneratedKeyGeneration.BY_DEFAULT:
            pairs.append((GeneratedKeyOption.GENERATION, self.generation.value))
        for option, value in (
            (GeneratedKeyOption.START, self.start),
            (GeneratedKeyOption.INCREMENT, self.increment),
            (GeneratedKeyOption.MINVALUE, self.minvalue),
            (GeneratedKeyOption.MAXVALUE, self.maxvalue),
            (GeneratedKeyOption.CYCLE, self.cycle),
        ):
            if value is not None:
                pairs.append((option, value))
        return tuple(pairs)


@dataclass(frozen=True)
class GeneratedKeyRequest:
    """The shared question every dialect answers.

    ``default_type`` is a fact: the suggestion may ``isinstance`` it but never
    format it. A sequence preference may name the namespace and owner it should
    use. ``requested`` is empty when no property report is wanted.
    """

    default_type: "DataType"
    preference: GeneratedKeyPreference = GeneratedKeyPreference.ANY
    options: GeneratedKeyOptions = field(default_factory=GeneratedKeyOptions)
    declared: bool = False
    namespace: Optional[str] = None
    owner: Optional[str] = None
    requested: Tuple[GeneratedKeyProperty, ...] = ()

    PROPERTIES = (
        GeneratedKeyProperty.PREFERENCE,
        GeneratedKeyProperty.OPTIONS,
        GeneratedKeyProperty.SEQUENCE,
        GeneratedKeyProperty.STORAGE_TYPE,
    )

    def __post_init__(self) -> None:
        if not isinstance(self.preference, GeneratedKeyPreference):
            raise ValueError(
                f"preference must be a GeneratedKeyPreference, got {self.preference!r}"
            )
        if not isinstance(self.options, GeneratedKeyOptions):
            raise TypeError(
                f"options must be a GeneratedKeyOptions, got {self.options!r}"
            )
        requested = tuple(
            GeneratedKeyProperty(item) if isinstance(item, str) else item
            for item in self.requested
        )
        unknown = [item for item in requested if item not in self.PROPERTIES]
        if unknown:
            raise ValueError(
                f"properties {unknown!r} are not declared by this request; "
                f"it knows {list(self.PROPERTIES)!r}"
            )
        object.__setattr__(self, "requested", requested)


@dataclass(frozen=True)
class GeneratedKeyOptionReport:
    """Whether one requested option survived, and why not when it did not."""

    name: GeneratedKeyOption
    value: str
    honoured: bool
    reason: str = ""

    def __post_init__(self) -> None:
        if isinstance(self.name, str) and not isinstance(self.name, GeneratedKeyOption):
            object.__setattr__(self, "name", GeneratedKeyOption(self.name))
        if not isinstance(self.name, GeneratedKeyOption):
            raise ValueError(f"name must be a GeneratedKeyOption, got {self.name!r}")
        if not self.honoured and not self.reason:
            raise ValueError("an option that did not survive explains why")


@dataclass(frozen=True)
class GeneratedKeySequencePlan:
    """What a sequence-backed answer asks the caller to create.

    This is a recipe, not SQL: ``create`` says whether a sequence object is
    needed, ``name`` is the dialect's suggested name (``None`` means the caller
    names it), ``schema`` is the namespace from the request, and ``owned_by``
    names the owning column where the dialect supports ownership. The column
    itself carries no clause; the caller wires the sequence's next value into
    the column default.
    """

    create: bool
    name: Optional[str] = None
    schema: Optional[str] = None
    owned_by: Optional[str] = None
    options: Tuple[GeneratedKeyOptionReport, ...] = ()


@dataclass(frozen=True)
class GeneratedKeySuggestion:
    """The one answer a dialect returns for the generated-key question.

    Invariants, enforced here:

    * ``refused`` => ``absent``, ``mechanism=NONE``, ``action=UNSUPPORTED``,
      no clause, non-empty alternatives (never ``NONE``) and a reason;
    * ``valued`` <=> the answer carries something executable -- a clause, a
      storage type for ``EMBED_IN_TYPE``, or a sequence plan;
    * ``SEQUENCE`` <=> a sequence plan is present;
    * ``EMBED_IN_TYPE`` => a storage type is present.
    """

    status: SuggestionAnswerStatus
    state: SuggestionValueState
    mechanism: GeneratedMechanism = GeneratedMechanism.NONE
    origin: GeneratedKeyOrigin = GeneratedKeyOrigin.ABSENT
    action: GeneratedKeyAction = GeneratedKeyAction.NO_ACTION
    storage_type: Optional["DataType"] = None
    clause: Optional["BaseExpression"] = None
    options: Tuple[GeneratedKeyOptionReport, ...] = ()
    sequence: Optional[GeneratedKeySequencePlan] = None
    alternatives: Tuple[GeneratedMechanism, ...] = ()
    reason: str = ""
    property_reports: Tuple[SuggestionPropertyReport, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.status, SuggestionAnswerStatus):
            raise ValueError(f"status must be a SuggestionAnswerStatus, got {self.status!r}")
        if not isinstance(self.state, SuggestionValueState):
            raise ValueError(f"state must be a SuggestionValueState, got {self.state!r}")
        if not isinstance(self.mechanism, GeneratedMechanism):
            raise ValueError(f"mechanism must be a GeneratedMechanism, got {self.mechanism!r}")
        if not isinstance(self.origin, GeneratedKeyOrigin):
            raise ValueError(f"origin must be a GeneratedKeyOrigin, got {self.origin!r}")
        if not isinstance(self.action, GeneratedKeyAction):
            raise ValueError(f"action must be a GeneratedKeyAction, got {self.action!r}")
        for alternative in self.alternatives:
            if not isinstance(alternative, GeneratedMechanism):
                raise ValueError(
                    f"alternatives must be GeneratedMechanism members, got {alternative!r}"
                )
            if alternative is GeneratedMechanism.NONE:
                raise ValueError("NONE is not an alternative")
        if len(set(self.alternatives)) != len(self.alternatives):
            raise ValueError("alternatives must not repeat")
        for report in self.options:
            if not isinstance(report, GeneratedKeyOptionReport):
                raise TypeError(
                    f"options must be GeneratedKeyOptionReport values, got {report!r}"
                )
        executable = (
            self.clause is not None
            or self.sequence is not None
            or (
                self.action is GeneratedKeyAction.EMBED_IN_TYPE
                and self.storage_type is not None
            )
        )
        valued = self.state is SuggestionValueState.VALUED
        if valued != executable:
            raise ValueError(
                "a valued answer carries an executable payload (clause, storage "
                "type or sequence plan): "
                f"got state={self.state!r}, clause={self.clause!r}, "
                f"storage_type={self.storage_type!r}, sequence={self.sequence!r}"
            )
        if valued and self.status is not SuggestionAnswerStatus.SATISFIED:
            raise ValueError("a valued answer is satisfied")
        if (
            self.status is SuggestionAnswerStatus.SATISFIED
            and valued
            and self.alternatives
        ):
            raise ValueError("a satisfied answer carries no alternatives")
        if self.action is GeneratedKeyAction.EMBED_IN_TYPE and self.storage_type is None:
            raise ValueError("EMBED_IN_TYPE requires a storage type")
        if self.action is GeneratedKeyAction.UNSUPPORTED:
            if self.mechanism is not GeneratedMechanism.NONE:
                raise ValueError("an unsupported answer reports mechanism=NONE")
            if self.clause is not None:
                raise ValueError("an unsupported answer carries no clause")
        if (self.mechanism is GeneratedMechanism.SEQUENCE) != (self.sequence is not None):
            raise ValueError("only a SEQUENCE answer carries a sequence plan, and it must")
        if self.status is SuggestionAnswerStatus.REFUSED:
            if self.state is not SuggestionValueState.ABSENT:
                raise ValueError("a refusal is an absent value")
            if self.mechanism is not GeneratedMechanism.NONE:
                raise ValueError("a refusal reports mechanism=NONE")
            if self.action is not GeneratedKeyAction.UNSUPPORTED:
                raise ValueError("a refusal reports action=UNSUPPORTED")
            if self.clause is not None:
                raise ValueError("a refusal carries no clause")
            if not self.alternatives:
                raise ValueError("a refusal names its alternatives")
            if not self.reason:
                raise ValueError("a refusal explains why")
        if self.mechanism is not GeneratedMechanism.NONE and self.mechanism in self.alternatives:
            raise ValueError("the chosen mechanism is not one of its own alternatives")

    @property
    def actionable(self) -> bool:
        """Whether the declaration has something to do."""
        return self.action in (
            GeneratedKeyAction.GENERATE,
            GeneratedKeyAction.EMBED_IN_TYPE,
        )

    @classmethod
    def valued(
        cls,
        mechanism: GeneratedMechanism,
        origin: GeneratedKeyOrigin,
        action: GeneratedKeyAction,
        **kwargs,
    ) -> "GeneratedKeySuggestion":
        """A satisfied answer that carries an executable payload."""
        return cls(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            mechanism=mechanism,
            origin=origin,
            action=action,
            **kwargs,
        )

    @classmethod
    def no_action(
        cls, origin: GeneratedKeyOrigin = GeneratedKeyOrigin.ABSENT, **kwargs
    ) -> "GeneratedKeySuggestion":
        """A satisfied answer with nothing to append."""
        return cls(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.ABSENT,
            origin=origin,
            **kwargs,
        )

    @classmethod
    def refused(
        cls,
        alternatives: Tuple[GeneratedMechanism, ...],
        reason: str,
        **kwargs,
    ) -> "GeneratedKeySuggestion":
        """A refusal that names what the caller can use instead."""
        return cls(
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.ABSENT,
            mechanism=GeneratedMechanism.NONE,
            action=GeneratedKeyAction.UNSUPPORTED,
            alternatives=alternatives,
            reason=reason,
            **kwargs,
        )


@dataclass(frozen=True)
class GeneratedKeyResolution:
    """Whether the dialect has the generated-key decision point, and its answer.

    ``implemented=False`` => ``answer=None``; ``implemented=True`` => the
    answer is a :class:`GeneratedKeySuggestion`. This is the only expression of
    a structural skip; an ``absent`` value never stands in for it.
    """

    implemented: bool
    answer: Optional[GeneratedKeySuggestion] = None

    def __post_init__(self) -> None:
        if self.implemented and self.answer is None:
            raise ValueError("an implemented resolution carries an answer")
        if not self.implemented and self.answer is not None:
            raise ValueError("a structural skip carries no answer")


def option_reports(
    options: GeneratedKeyOptions,
    accepted: Mapping[GeneratedKeyOption, bool],
    mechanism: str,
) -> Tuple[GeneratedKeyOptionReport, ...]:
    """Report every requested option the mechanism cannot honour.

    ``accepted`` is the backend's own probe answer per option. Only an option
    the caller actually asked for is reported: ``BY DEFAULT`` and an unset
    value are the absence of a request, not a refusal.
    """
    reports = []
    for option, value in options.requested():
        honoured = bool(accepted.get(option, accepted.get(option.value, False)))
        reports.append(
            GeneratedKeyOptionReport(
                name=option,
                value=str(value),
                honoured=honoured,
                reason="" if honoured else f"{mechanism} cannot express {option.value}",
            )
        )
    return tuple(reports)


def accepted_option_values(
    options: GeneratedKeyOptions,
    accepted: Mapping[GeneratedKeyOption, bool],
) -> Dict[str, object]:
    """The clause keyword arguments that survive the backend's probes.

    ``cycle`` has two spellings in the identity grammar, so a requested
    ``cycle=False`` becomes ``no_cycle=True`` rather than a dropped option.
    """
    values: Dict[str, object] = {}
    for option, value in options.requested():
        if not (accepted.get(option, accepted.get(option.value, False))):
            continue
        if option is GeneratedKeyOption.GENERATION:
            values["generation"] = value
        elif option is GeneratedKeyOption.CYCLE:
            values["cycle" if value else "no_cycle"] = True
        else:
            values[option.value] = value
    return values


def column_parts(dialect: Any, data_type: "DataType") -> Tuple[Any, list]:
    """The storage type and auto-increment attributes a bare int field needs.

    A column definition can only carry a clause; it cannot create the sequence
    object some dialects answer with, so that case is refused rather than
    silently dropping the key. A dialect without the protocol keeps the
    caller's type and adds no attribute.
    """
    from ...dialect.exceptions import UnsupportedFeatureError
    from ..protocols import GeneratedKeySuggestionSupport

    if not isinstance(dialect, GeneratedKeySuggestionSupport):
        return data_type, []
    answer = dialect.suggest_generated_key(GeneratedKeyRequest(default_type=data_type))
    if answer.action is GeneratedKeyAction.UNSUPPORTED:
        raise UnsupportedFeatureError(
            dialect.name,
            "generated key column",
            answer.reason
            or "the dialect reports no generated-key mechanism for this column",
        )
    if answer.sequence is not None:
        raise UnsupportedFeatureError(
            dialect.name,
            "generated key column",
            "the only available mechanism is a SEQUENCE object, which a "
            "column definition cannot create; create the sequence and wire "
            "its next value into the column default, or use a version with "
            "an inline generated-key clause",
        )
    if answer.actionable:
        attributes = [answer.clause] if answer.clause is not None else []
        return answer.storage_type or data_type, attributes
    return data_type, []


__all__ = [
    "GeneratedKeyAction",
    "GeneratedKeyGeneration",
    "GeneratedKeyOption",
    "GeneratedKeyOptionReport",
    "GeneratedKeyOptions",
    "GeneratedKeyOrigin",
    "GeneratedKeyPreference",
    "GeneratedKeyProperty",
    "GeneratedKeyRequest",
    "GeneratedKeyResolution",
    "GeneratedKeySequencePlan",
    "GeneratedKeySuggestion",
    "GeneratedMechanism",
    "accepted_option_values",
    "column_parts",
    "option_reports",
]
