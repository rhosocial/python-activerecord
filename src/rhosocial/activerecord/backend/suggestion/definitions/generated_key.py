# src/rhosocial/activerecord/backend/suggestion/definitions/generated_key.py
"""Value definitions for the generated-key suggestion.

The suggestion answers one question: *how should this dialect declare and
supply a database-generated key?* The request carries the caller's facts and
any explicit preference; the answer carries the mechanism the dialect can
honour, the options that survived, and -- when the preference cannot be
honoured -- the alternatives rather than a silent substitution.

Version, connection and SQL text stay out of the request: version lives on the
dialect (``self``), the connection belongs to the backend, and the suggestion
layer never renders SQL.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Dict, Mapping, Optional, Tuple

if TYPE_CHECKING:  # pragma: no cover
    from ...expression.bases.bases import BaseExpression
    from ...expression.types import DataType


class GeneratedKeyPreference(str, Enum):
    """Which mechanism the caller asks for.

    ``ANY`` asks the dialect for its documented default. The named members ask
    for one mechanism specifically: a dialect that cannot express it answers
    ``unsupported`` with ``alternatives`` instead of quietly choosing another
    mechanism.
    """

    ANY = "any"
    AUTO_INCREMENT = "auto_increment"
    IDENTITY = "identity"
    SERIAL = "serial"
    SEQUENCE = "sequence"


class GeneratedMechanism(str, Enum):
    """The mechanism a dialect actually uses (or reports as unavailable)."""

    AUTO_INCREMENT = "auto_increment"
    IDENTITY = "identity"
    SERIAL = "serial"
    SEQUENCE = "sequence"
    CLIENT = "client"
    NONE = "none"


class GeneratedKeyOrigin(str, Enum):
    """Where the answered mechanism comes from.

    ``substituted`` is reserved for a caller who explicitly permits a
    replacement; the default answer never substitutes silently.
    """

    NATIVE = "native"
    EMULATED = "emulated"
    SUBSTITUTED = "substituted"
    ABSENT = "absent"


class GeneratedKeyAction(str, Enum):
    """What the declaration should do with the column.

    Values are deliberately strings, so the state travels as plain words on
    artifacts and logs rather than as an enum pickled by one process and
    compared in another.
    """

    GENERATE = "generate"
    EMBED_IN_TYPE = "embedded-in-type"
    NO_ACTION = "no-action"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class GeneratedKeyOptions:
    """The options the caller asked for, independent of any mechanism's grammar."""

    generation: str = "BY DEFAULT"
    start: Optional[int] = None
    increment: Optional[int] = None
    minvalue: Optional[int] = None
    maxvalue: Optional[int] = None
    cycle: Optional[bool] = None

    def __post_init__(self) -> None:
        """Reject a generation mode the framework does not model."""
        normalized = self.generation.upper()
        if normalized not in ("ALWAYS", "BY DEFAULT"):
            raise ValueError(
                "generation must be 'ALWAYS' or 'BY DEFAULT', "
                f"got {self.generation!r}"
            )

    @property
    def generation_mode(self) -> str:
        """The normalised generation mode."""
        return self.generation.upper()


@dataclass(frozen=True)
class GeneratedKeyRequest:
    """The shared question every dialect answers.

    Only facts the ActiveRecord layer can supply uniformly belong here. A
    sequence preference may name the namespace and owner it should use;
    everything else the dialect reads from itself.
    """

    default_type: "DataType"
    preference: GeneratedKeyPreference = GeneratedKeyPreference.ANY
    options: GeneratedKeyOptions = field(default_factory=GeneratedKeyOptions)
    declared: bool = False
    namespace: Optional[str] = None
    owner: Optional[str] = None


@dataclass(frozen=True)
class GeneratedKeyOptionReport:
    """Whether one requested option survived, and why not when it did not."""

    name: str
    value: str
    honoured: bool
    reason: str = ""


@dataclass(frozen=True)
class GeneratedKeySequencePlan:
    """What a sequence-backed answer asks the caller to create.

    This is a recipe, not SQL: ``create`` says whether a sequence object is
    needed, ``name`` is the dialect's suggested name (``None`` means the caller
    names it), and ``owned_by`` names the owning column where the dialect
    supports ownership. The column itself carries no clause; the caller wires
    the sequence's next value into the column default.
    """

    create: bool
    name: Optional[str] = None
    owned_by: Optional[str] = None
    options: Tuple[GeneratedKeyOptionReport, ...] = ()


@dataclass(frozen=True)
class GeneratedKeySuggestion:
    """The one answer a dialect returns for the generated-key question.

    ``action`` says what happens to the column; ``mechanism`` names the
    mechanism the answer relies on. A preference the dialect cannot honour is
    reported as ``action=UNSUPPORTED`` with ``alternatives`` and a ``reason``,
    never as a silent replacement.
    """

    mechanism: GeneratedMechanism
    origin: GeneratedKeyOrigin
    action: GeneratedKeyAction
    storage_type: Optional["DataType"] = None
    clause: Optional["BaseExpression"] = None
    options: Tuple[GeneratedKeyOptionReport, ...] = ()
    sequence: Optional[GeneratedKeySequencePlan] = None
    alternatives: Tuple[GeneratedMechanism, ...] = ()
    reason: str = ""

    def __post_init__(self) -> None:
        """Keep the answer internally consistent."""
        if self.action is GeneratedKeyAction.UNSUPPORTED:
            if self.mechanism is not GeneratedMechanism.NONE:
                raise ValueError("an unsupported answer must report mechanism=NONE")
            if self.clause is not None:
                raise ValueError("an unsupported answer must not carry a clause")
        if self.action is GeneratedKeyAction.EMBED_IN_TYPE and self.storage_type is None:
            raise ValueError("EMBED_IN_TYPE requires a storage type")
        if self.mechanism is GeneratedMechanism.SEQUENCE and self.sequence is None:
            raise ValueError("a SEQUENCE answer requires a sequence plan")
        if self.mechanism is not GeneratedMechanism.SEQUENCE and self.sequence is not None:
            raise ValueError("only a SEQUENCE answer may carry a sequence plan")

    @property
    def actionable(self) -> bool:
        """Whether the declaration has something to do."""
        return self.action in (
            GeneratedKeyAction.GENERATE,
            GeneratedKeyAction.EMBED_IN_TYPE,
        )


_OPTION_NAMES = ("generation", "start", "increment", "minvalue", "maxvalue", "cycle")


def option_reports(
    options: GeneratedKeyOptions,
    accepted: Mapping[str, bool],
    mechanism: str,
) -> Tuple[GeneratedKeyOptionReport, ...]:
    """Report every requested option the mechanism cannot honour.

    ``accepted`` is the backend's own probe answer per option name. Only an
    option the caller actually asked for is reported: ``BY DEFAULT`` and an
    unset value are the absence of a request, not a refusal.
    """
    reports = []
    for name in _OPTION_NAMES:
        if name == "generation":
            requested = options.generation_mode != "BY DEFAULT"
            value = options.generation_mode
        else:
            requested = getattr(options, name) is not None
            value = str(getattr(options, name))
        if not requested:
            continue
        honoured = bool(accepted.get(name, False))
        reports.append(
            GeneratedKeyOptionReport(
                name=name,
                value=value,
                honoured=honoured,
                reason="" if honoured else f"{mechanism} cannot express {name}",
            )
        )
    return tuple(reports)


def accepted_option_values(
    options: GeneratedKeyOptions,
    accepted: Mapping[str, bool],
) -> Dict[str, object]:
    """The clause keyword arguments that survive the backend's probes.

    ``cycle`` has two spellings in the identity grammar, so a requested
    ``cycle=False`` becomes ``no_cycle=True`` rather than a dropped option.
    """
    values: Dict[str, object] = {}
    for name in _OPTION_NAMES:
        if name == "generation":
            if options.generation_mode != "BY DEFAULT" and accepted.get("generation"):
                values["generation"] = options.generation_mode
            continue
        value = getattr(options, name)
        if value is None or not accepted.get(name):
            continue
        if name == "cycle":
            values["cycle" if value else "no_cycle"] = True
        else:
            values[name] = value
    return values


__all__ = [
    "GeneratedKeyPreference",
    "GeneratedMechanism",
    "GeneratedKeyOrigin",
    "GeneratedKeyAction",
    "GeneratedKeyOptions",
    "GeneratedKeyRequest",
    "GeneratedKeyOptionReport",
    "GeneratedKeySequencePlan",
    "GeneratedKeySuggestion",
    "option_reports",
    "accepted_option_values",
]
