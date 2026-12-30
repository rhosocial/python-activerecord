# src/rhosocial/activerecord/backend/analysis/index_coverage.py
"""Static index-coverage analysis over introspection metadata.

This module answers one question without touching a database: *if this query
ran on this index, would every column it references be available from the index
alone?*  It reads :class:`~...introspection.types.IndexInfo` values and returns
a verdict per index; it never formats SQL, never executes anything and never
reaches into a backend.

The analysis is set-based, not plan-based.  It does not know whether the
optimizer would choose the index, whether a predicate is sargable, or whether a
key column is used as a prefix of the key.  ``COVERING`` therefore means "the
index stores every referenced column", not "the server will run this from the
index".  When the metadata cannot prove that much the verdict is ``UNKNOWN`` --
never a guess.

Candidate key columns
---------------------

Each index contributes one report.  Its key columns are ``index.columns``
entries with ``is_included=False``, in metadata order:

* when every key entry declares a positive ``ordinal_position``, entries are
  ordered by that position;
* otherwise the list order is kept exactly as given.

``IndexCoverageRules.appends_primary_key`` models InnoDB's implicit suffix:
when true, the request's primary-key columns are appended after the explicit
key columns, skipping any that are already present.  The suffix belongs to the
verdict only -- advice never restates it, because a caller does not write it.

Roles and included columns
--------------------------

Key columns cover every role.  ``is_included=True`` entries (PostgreSQL
``INCLUDE``) are leaf-only copies: they cover ``QueryColumnRole.OUTPUT`` and
nothing else, and only when ``include_columns_cover`` is true.  They never
cover ``PREDICATE``, ``JOIN``, ``ORDER`` or ``GROUP`` facts.  An included entry
whose ``expression`` is set is not treated as storing a plain column at all.

A column used in several roles is covered only when every one of its roles is
covered, so an output copy in an INCLUDE clause does not rescue a predicate on
the same column.

Conservative blockers (``UNKNOWN``)
-----------------------------------

Any of the following makes the index ``UNKNOWN`` for this query, because the
metadata cannot prove what the index stores:

* an expression key (``expression`` is not None) -- the stored value is not a
  plain column and cannot be matched to a query column;
* a prefix key (``prefix_length`` is not None) when ``prefix_breaks_coverage``
  is true -- the index stores only a leading fragment of the value, so the full
  value still has to come from the table.  The verdict is ``UNKNOWN`` rather
  than ``NEEDS_LOOKUP``: whether the truncated value answers the query depends
  on the comparison and on what the query reads, which static metadata cannot
  settle.  Because the check is per key column, a prefix key the query does not
  mention still blocks a ``COVERING`` verdict -- v1 declines to reason about
  which truncated values are read;
* a partial index (``filter_condition`` is not None) when
  ``partial_index_needs_implication`` is true -- the query predicate would have
  to imply the index predicate, and proving that is not a static metadata
  question.  The analyzer does not attempt the proof on text it cannot read;
* no query columns at all -- there is nothing to prove, so no verdict is
  claimed.  An empty query is not evidence of coverage.

All triggered blockers are named in ``reason``, in the fixed order above.

Visibility
----------

``is_visible=False`` (MySQL's invisible index) does not change the static shape
of the index and therefore does not change the verdict; ``reason`` notes that
the optimizer will not choose it on its own.  Whether a hidden index is a
candidate is the caller's decision.

Precedence and the filled lists
-------------------------------

``UNKNOWN`` wins over ``NEEDS_LOOKUP``, which wins over ``COVERING``.  The
lists are filled accordingly:

* ``UNKNOWN``: both lists are empty -- the analyzer decided nothing, and
  listing partially matched columns would present a proof it does not have;
* ``NEEDS_LOOKUP``: ``covered_columns`` holds the columns whose every
  referenced role the index satisfies, ``uncovered_columns`` holds the rest;
* ``COVERING``: ``covered_columns`` holds every referenced column and
  ``uncovered_columns`` is empty.

Both lists are deduplicated by column name and ordered by the first appearance
in ``request.query_columns``.  Reports follow ``request.indexes`` order.

Advice
------

:meth:`IndexCoverageAnalyzer.advise` describes how one existing index could
cover the query: it appends only the uncovered columns that are not already
key columns.  It answers only for a ``NEEDS_LOOKUP`` report and returns
``None`` for ``COVERING`` (nothing to add) and ``UNKNOWN`` (nothing proved).
``use_include`` stays ``False`` in this version: the guidance is aimed at
engines whose only lever is additional key columns (MySQL has no ``INCLUDE``
clause).  A report naming an index the request does not hold is a caller error
and raises ``ValueError``.  A hidden index still gets advice -- the caller
decides whether to surface it.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Tuple

from ..introspection.types import IndexColumnInfo, IndexInfo


class QueryColumnRole(str, Enum):
    """Why the query references a column."""

    __str__ = str.__str__

    PREDICATE = "predicate"
    JOIN = "join"
    ORDER = "order"
    GROUP = "group"
    OUTPUT = "output"


@dataclass(frozen=True)
class QueryColumnFact:
    """One column the query references, and the role that references it.

    ``role`` accepts a :class:`QueryColumnRole` member or its string value;
    anything else is refused.  A query that uses a column in several ways
    submits it once per role instead of merging the roles into one fact.
    """

    column: str
    role: QueryColumnRole = QueryColumnRole.OUTPUT

    def __post_init__(self) -> None:
        if not isinstance(self.role, QueryColumnRole):
            object.__setattr__(self, "role", QueryColumnRole(self.role))


class IndexCoverageVerdict(str, Enum):
    """What a static analysis can say about one index and one query."""

    __str__ = str.__str__

    COVERING = "covering"
    NEEDS_LOOKUP = "needs_lookup"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class IndexCoverageRules:
    """Engine facts the analysis must honour.

    ``appends_primary_key`` models InnoDB storing the primary key implicitly
    after the explicit key columns.  ``include_columns_cover`` decides whether
    leaf-only ``INCLUDE`` columns satisfy output references.
    ``prefix_breaks_coverage`` makes a prefix key block a covering verdict.
    ``partial_index_needs_implication`` makes a partial index ``UNKNOWN``
    unless the caller can prove the predicate implication elsewhere.  Turning a
    flag off is a statement about the engine, not a relaxation of the analysis:
    the caller then asserts the metadata shape is sufficient.
    """

    appends_primary_key: bool = False
    include_columns_cover: bool = True
    prefix_breaks_coverage: bool = True
    partial_index_needs_implication: bool = True


@dataclass(frozen=True)
class IndexCoverageRequest:
    """The facts one coverage question is asked with.

    ``table_name`` names the table the index metadata came from and is used by
    callers, not by the analysis.  ``primary_key`` is the table's primary-key
    column list, needed only when ``appends_primary_key`` is on.
    ``query_columns`` carries one fact per column-role pair and must hold
    :class:`QueryColumnFact` values; ``indexes`` must hold
    :class:`~...introspection.types.IndexInfo` values.
    """

    table_name: str
    primary_key: Tuple[str, ...]
    query_columns: Tuple[QueryColumnFact, ...]
    indexes: Tuple[IndexInfo, ...]

    def __post_init__(self) -> None:
        for fact in self.query_columns:
            if not isinstance(fact, QueryColumnFact):
                raise ValueError(f"query_columns must hold QueryColumnFact, got {fact!r}")
        for index in self.indexes:
            if not isinstance(index, IndexInfo):
                raise ValueError(f"indexes must hold IndexInfo, got {index!r}")


@dataclass(frozen=True)
class IndexCoverageReport:
    """One index's verdict for one query.

    ``covered_columns`` and ``uncovered_columns`` follow the precedence rules
    in the module docstring: both empty for ``UNKNOWN``, split for
    ``NEEDS_LOOKUP``, all covered and nothing uncovered for ``COVERING``.
    """

    index_name: str
    verdict: IndexCoverageVerdict
    covered_columns: Tuple[str, ...] = ()
    uncovered_columns: Tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class CoveringIndexAdvice:
    """How an existing index could be made to cover the query.

    ``key_columns`` is the index's current key, without the implicit
    primary-key suffix and without included entries.  ``append_columns`` is
    the uncovered list minus what the key already holds.  ``use_include`` is
    reserved for engines that separate key order from leaf storage; this
    version always writes ``False``.
    """

    base_index: str
    key_columns: Tuple[str, ...]
    append_columns: Tuple[str, ...]
    use_include: bool = False


class IndexCoverageAnalyzer:
    """Decide coverage per index, and advise how to close a gap.

    The analyzer is stateless apart from its rules and holds no database, no
    dialect and no formatter.  One instance may serve many requests; the rules
    are engine facts and do not vary per query.
    """

    def __init__(self, rules: IndexCoverageRules) -> None:
        self.rules = rules

    def analyze(self, request: IndexCoverageRequest) -> Tuple[IndexCoverageReport, ...]:
        """Return one report per index in ``request.indexes`` order."""
        return tuple(self._analyze_index(request, index) for index in request.indexes)

    def advise(
        self,
        request: IndexCoverageRequest,
        report: IndexCoverageReport,
    ) -> Optional[CoveringIndexAdvice]:
        """Advise how the reported index could cover the query.

        Only a ``NEEDS_LOOKUP`` report yields advice.  ``COVERING`` returns
        ``None`` because nothing is missing, and ``UNKNOWN`` returns ``None``
        because nothing was proved.  An index the request does not hold raises
        ``ValueError`` -- that is an inconsistent request/report pair, not a
        legitimate "no advice" answer.  ``None`` is also returned when the
        uncovered columns are already key columns, although that state cannot
        normally produce ``NEEDS_LOOKUP``.
        """
        if report.verdict is not IndexCoverageVerdict.NEEDS_LOOKUP:
            return None
        index = self._find_index(request, report.index_name)
        if index is None:
            raise ValueError(
                f"report names index {report.index_name!r}, not present in the request"
            )
        key_columns = tuple(dict.fromkeys(entry.name for entry in self._ordered_key_entries(index)))
        append_columns = tuple(
            dict.fromkeys(
                column for column in report.uncovered_columns if column not in key_columns
            )
        )
        if not append_columns:
            return None
        return CoveringIndexAdvice(
            base_index=index.name,
            key_columns=key_columns,
            append_columns=append_columns,
        )

    def _analyze_index(
        self,
        request: IndexCoverageRequest,
        index: IndexInfo,
    ) -> IndexCoverageReport:
        if not request.query_columns:
            return IndexCoverageReport(
                index_name=index.name,
                verdict=IndexCoverageVerdict.UNKNOWN,
                reason=self._compose_reason(
                    index,
                    "the query references no columns, so there is nothing to prove",
                ),
            )
        key_entries = self._ordered_key_entries(index)
        blockers = self._blockers(index, key_entries)
        if blockers:
            return IndexCoverageReport(
                index_name=index.name,
                verdict=IndexCoverageVerdict.UNKNOWN,
                reason=self._compose_reason(index, "; ".join(blockers)),
            )
        key_names = [entry.name for entry in key_entries]
        if self.rules.appends_primary_key:
            for name in request.primary_key:
                if name not in key_names:
                    key_names.append(name)
        included_names = [
            entry.name for entry in self._included_entries(index) if entry.expression is None
        ]
        covered, uncovered = self._classify_columns(
            request.query_columns, key_names, included_names
        )
        if uncovered:
            return IndexCoverageReport(
                index_name=index.name,
                verdict=IndexCoverageVerdict.NEEDS_LOOKUP,
                covered_columns=tuple(covered),
                uncovered_columns=tuple(uncovered),
                reason=self._compose_reason(
                    index,
                    "columns not supplied by the index: " + ", ".join(uncovered),
                ),
            )
        return IndexCoverageReport(
            index_name=index.name,
            verdict=IndexCoverageVerdict.COVERING,
            covered_columns=tuple(covered),
            reason=self._compose_reason(index, ""),
        )

    def _blockers(
        self,
        index: IndexInfo,
        key_entries: List[IndexColumnInfo],
    ) -> List[str]:
        blockers: List[str] = []
        for entry in key_entries:
            if entry.expression is not None:
                blockers.append(
                    f"key column {entry.name!r} is an expression, whose stored "
                    "value cannot be matched to a query column"
                )
        if self.rules.prefix_breaks_coverage:
            for entry in key_entries:
                if entry.prefix_length is not None:
                    blockers.append(
                        f"key column {entry.name!r} stores only a "
                        f"{entry.prefix_length}-unit prefix of its value, "
                        "so the full value is not in the index"
                    )
        if self.rules.partial_index_needs_implication and index.filter_condition is not None:
            blockers.append(
                f"the index is partial ({index.filter_condition!r}); whether the "
                "query predicate implies the index predicate is not proved"
            )
        return blockers

    def _classify_columns(
        self,
        query_columns: Tuple[QueryColumnFact, ...],
        key_names: List[str],
        included_names: List[str],
    ) -> Tuple[List[str], List[str]]:
        roles: Dict[str, List[QueryColumnRole]] = {}
        for fact in query_columns:
            roles.setdefault(fact.column, []).append(fact.role)
        covered: List[str] = []
        uncovered: List[str] = []
        for column, column_roles in roles.items():
            if all(
                self._role_covered(role, column, key_names, included_names) for role in column_roles
            ):
                covered.append(column)
            else:
                uncovered.append(column)
        return covered, uncovered

    def _role_covered(
        self,
        role: QueryColumnRole,
        column: str,
        key_names: List[str],
        included_names: List[str],
    ) -> bool:
        if column in key_names:
            return True
        if role is QueryColumnRole.OUTPUT and self.rules.include_columns_cover:
            return column in included_names
        return False

    def _compose_reason(self, index: IndexInfo, reason: str) -> str:
        note = self._visibility_note(index)
        if not reason:
            return note
        if not note:
            return reason
        return f"{reason}; {note}"

    @staticmethod
    def _visibility_note(index: IndexInfo) -> str:
        if index.is_visible:
            return ""
        return (
            "the index is invisible to the optimizer, so it will not be chosen "
            "automatically; the verdict describes its shape only"
        )

    @staticmethod
    def _ordered_key_entries(index: IndexInfo) -> List[IndexColumnInfo]:
        entries = [entry for entry in index.columns if not entry.is_included]
        if all(entry.ordinal_position > 0 for entry in entries):
            return sorted(entries, key=lambda entry: entry.ordinal_position)
        return entries

    @staticmethod
    def _included_entries(index: IndexInfo) -> List[IndexColumnInfo]:
        return [entry for entry in index.columns if entry.is_included]

    @staticmethod
    def _find_index(
        request: IndexCoverageRequest,
        name: str,
    ) -> Optional[IndexInfo]:
        for index in request.indexes:
            if index.name == name:
                return index
        return None


__all__ = [
    "CoveringIndexAdvice",
    "IndexCoverageAnalyzer",
    "IndexCoverageReport",
    "IndexCoverageRequest",
    "IndexCoverageRules",
    "IndexCoverageVerdict",
    "QueryColumnFact",
    "QueryColumnRole",
]
