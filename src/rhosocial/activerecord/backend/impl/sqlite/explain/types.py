# src/rhosocial/activerecord/backend/impl/sqlite/explain/types.py
"""
SQLite-specific EXPLAIN result types.

SQLite has two EXPLAIN modes with completely different output schemas:

1. ``EXPLAIN <stmt>``
   Returns the bytecode program SQLite uses to execute the statement.
   Columns: addr, opcode, p1, p2, p3, p4, p5, comment

2. ``EXPLAIN QUERY PLAN <stmt>``
   Returns a human-readable description of the query strategy.
   Columns: id, parent, notused, detail

Each result class answers the same question -- how did the plan use an index --
from the evidence its own mode carries. The evidence is read as *what the plan
opens and where it points*, never as a count of opcodes or keywords: counting
opens cannot tell a table cursor from an index cursor, a covering index scan
from a covering search, or a rowid seek from a secondary-index seek.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, FrozenSet, List, Optional, Set, Tuple

from pydantic import BaseModel

from rhosocial.activerecord.backend.explain.types import BaseExplainResult
from rhosocial.activerecord.backend.explain.usage import IndexUsage
from rhosocial.activerecord.backend.textscan import leading_word

#: Bytecode opcodes that open a cursor on a b-tree. ``OpenRead`` opens it for
#: reading and ``OpenWrite`` for writing; a statement that reads can still open
#: cursors for writing, because an UPDATE navigates cursors it writes.
_CURSOR_OPEN_OPCODES = ("OpenRead", "OpenWrite")
#: Bytecode opcodes that position a cursor on a key. A seek on a table cursor
#: addresses the table by its rowid; a seek on an index cursor addresses a
#: secondary index.
_CURSOR_SEEK_OPCODES = ("SeekGE", "SeekGT", "SeekLE", "SeekLT", "SeekEQ", "SeekRowid")
#: Bytecode opcodes that step a cursor through its b-tree, one entry at a time.
_CURSOR_STEP_OPCODES = ("Rewind", "Last", "Next", "Prev")
#: Bytecode opcodes that count a b-tree's entries without stepping through it.
#: ``COUNT(*)`` over a table or a covering index is planned this way.
_CURSOR_COUNT_OPCODES = ("Count",)
#: SQLite writes a ``KeyInfo`` record as the P4 operand of an index cursor.
#: The record's text form is ``k(n,,)``; a table cursor carries the table's
#: field count instead (a bare number such as ``"4"``), or no P4 at all.
_INDEX_KEY_INFO_PREFIX = "k("
#: The query-plan detail prefixes that report how a relation is read. Every
#: other row is structural: it says nested work happens (``MULTI-INDEX OR``,
#: ``SCALAR SUBQUERY``, ``USE TEMP B-TREE ...``), not how a relation is read.
_QUERY_PLAN_ACCESS_KEYWORDS = ("SCAN", "SEARCH")


class SQLiteCursorKind(str, Enum):
    """Which b-tree an ``OpenRead``/``OpenWrite`` row opened."""

    __str__ = str.__str__

    #: The table's own rowid b-tree. A ``WITHOUT ROWID`` table's primary-key
    #: b-tree is an *index* b-tree; bytecode cannot tell it from a secondary
    #: index, which is a limitation documented on ``SQLiteExplainResult``.
    TABLE = "table"
    #: An index b-tree, including SQLite's automatic indexes.
    INDEX = "index"


@dataclass(frozen=True)
class SQLiteCursorInventory:
    """The cursors a VDBE program opens, and the ones it reads.

    This value object reads the bytecode once so the three questions -- which
    b-tree a cursor is on, whether that cursor is read, and whether a table is
    scanned -- cannot be answered from three different readings of the same
    program.

    Attributes:
        has_opens: Whether the program opened any cursor at all. An empty
            program opened nothing, so it carries no evidence either way.
        table_cursors: Cursor numbers opened on a table's b-tree.
        index_read_cursors: Index cursor numbers this program reads.
        scanned: Whether at least one table cursor is read end to end.
        unrecognised: Whether an open row's P4 operand named neither a table
            nor an index b-tree.
    """

    has_opens: bool
    table_cursors: FrozenSet[int]
    index_read_cursors: FrozenSet[int]
    scanned: bool
    unrecognised: bool

    @classmethod
    def of(cls, rows: List["SQLiteExplainRow"]) -> "SQLiteCursorInventory":
        """Read a program's open, seek, step and count rows into one inventory.

        An ``OpenRead`` marks a read of its b-tree. An ``OpenWrite`` does too
        when the program seeks or steps that cursor, because an UPDATE reads
        the rows it rewrites; an index cursor opened only to record a changed
        row (``IdxInsert``) is written, not read. A table cursor is *scanned*
        when the program steps it without seeking it (``Rewind``/``Next``), or
        when ``Count`` reads its entry count directly -- both read every entry
        of the table, which is what a full scan means.
        """
        opens = [row for row in rows if row.opcode in _CURSOR_OPEN_OPCODES]
        seeked = {row.p1 for row in rows if row.opcode in _CURSOR_SEEK_OPCODES}
        stepped = {row.p1 for row in rows if row.opcode in _CURSOR_STEP_OPCODES}
        counted = {row.p1 for row in rows if row.opcode in _CURSOR_COUNT_OPCODES}

        table_cursors: Set[int] = set()
        index_read_cursors: Set[int] = set()
        unrecognised = False
        for row in opens:
            kind = cls.cursor_kind(row.p4)
            if kind is None:
                unrecognised = True
            elif kind is SQLiteCursorKind.TABLE:
                table_cursors.add(row.p1)
            elif row.opcode == "OpenRead" or row.p1 in seeked or row.p1 in stepped:
                index_read_cursors.add(row.p1)

        scanned = any(
            (cursor in stepped and cursor not in seeked)
            or (cursor in counted and cursor not in seeked and cursor not in stepped)
            for cursor in table_cursors
        )
        return cls(
            has_opens=bool(opens),
            table_cursors=frozenset(table_cursors),
            index_read_cursors=frozenset(index_read_cursors),
            scanned=scanned,
            unrecognised=unrecognised,
        )

    @staticmethod
    def cursor_kind(p4: Optional[str]) -> Optional[SQLiteCursorKind]:
        """Which b-tree a cursor-open row names, read from its P4 operand.

        SQLite puts the b-tree's key definition in P4. An index b-tree is
        opened with its ``KeyInfo`` record, whose text form starts with ``k(``
        -- ``k(2,,)`` for a two-column key, ``k(1,)`` for a ``WITHOUT ROWID``
        primary key. A table's rowid b-tree is opened with the table's field
        count instead, a bare number such as ``"4"``, or with no P4 at all in
        older output.

        P5 is a flags operand, not a kind marker, so it cannot stand in for
        P4: a ``DISTINCT`` index scan opens the index with ``P5=0``, while an
        ``UPDATE`` opens the table for writing with ``P5=8``. Reading the flag
        would call the first a table and the second an index, which is the
        opposite of what each cursor is on.

        Returns:
            ``TABLE`` or ``INDEX``, or ``None`` for an operand this classifier
            does not understand. A plan containing such a row is reported as
            ``UNKNOWN`` rather than guessed at.
        """
        if p4 is None:
            return SQLiteCursorKind.TABLE
        text = p4.strip()
        if text.startswith(_INDEX_KEY_INFO_PREFIX):
            return SQLiteCursorKind.INDEX
        if text.isdecimal():
            return SQLiteCursorKind.TABLE
        return None


class SQLiteRelationAccess(str, Enum):
    """How one query-plan row says a relation is read."""

    __str__ = str.__str__

    #: Every entry of the relation is read: a plain ``SCAN``.
    FULL_SCAN = "full_scan"
    #: An index narrows the rows and the table is still read: ``USING INDEX``
    #: (a search, or a full index scan), or a planner-made transient index.
    LOOKUP = "lookup"
    #: Every column the plan reads comes from the index: ``USING COVERING
    #: INDEX``, or its automatic form.
    COVERING = "covering"
    #: The row reports access that is not a secondary-index access, or not a
    #: b-tree access this classifier can read: a rowid ``INTEGER PRIMARY KEY``
    #: seek, a ``WITHOUT ROWID`` primary-key seek, a virtual-table plan, or a
    #: search SQLite itself marks ``(UNINDEXED)``.
    NO_SECONDARY_INDEX = "no_secondary_index"


@dataclass(frozen=True)
class SQLiteQueryPlanAccess:
    """One relation, and the access one ``EXPLAIN QUERY PLAN`` row reports.

    Attributes:
        relation: The name the plan printed, quoted when the query quoted it.
        access: What the row says about that relation.
    """

    relation: str
    access: SQLiteRelationAccess

    @classmethod
    def of(cls, detail: str) -> Optional["SQLiteQueryPlanAccess"]:
        """Read one plan row, or ``None`` for a structural row."""
        text = detail.strip()
        keyword = leading_word(text, 0, digits=False).upper()
        if keyword not in _QUERY_PLAN_ACCESS_KEYWORDS:
            return None
        relation, rest = cls.relation_token(text, len(keyword))
        return cls(relation=relation, access=cls.access_after(rest))

    @staticmethod
    def relation_token(text: str, start: int) -> Tuple[str, str]:
        """The relation name at *start*, and the text that follows it.

        The plan prints the relation as the query spelled it, so a quoted name
        keeps its quotes and may contain spaces; an unquoted name ends at the
        first space. ``SCAN t USING INDEX i`` gives ``("t", " USING INDEX i")``.
        """
        index = start
        while index < len(text) and text[index].isspace():
            index += 1
        if index >= len(text):
            return "", ""
        opener = text[index]
        if opener in "\"'`[":
            closer = "]" if opener == "[" else opener
            end = text.find(closer, index + 1)
            if end == -1:
                return text[index:], ""
            return text[index : end + 1], text[end + 1 :]
        end = index
        while end < len(text) and not text[end].isspace():
            end += 1
        return text[index:end], text[end:]

    @staticmethod
    def access_after(rest: str) -> SQLiteRelationAccess:
        """The access a row's text after the relation name reports.

        The keywords are SQLite's own, and the longer spellings are tested
        first so ``USING AUTOMATIC COVERING INDEX`` is not read as its
        ``USING AUTOMATIC INDEX`` prefix. A row with no ``USING`` clause is a
        full scan; a ``VIRTUAL TABLE`` access plan uses the module's own
        syntax, which is not a b-tree index access and stays unclassified.
        """
        upper = rest.strip().upper()
        if upper.startswith("USING AUTOMATIC COVERING INDEX"):
            return SQLiteRelationAccess.COVERING
        if upper.startswith("USING AUTOMATIC INDEX"):
            return SQLiteRelationAccess.LOOKUP
        if upper.startswith("USING COVERING INDEX"):
            return SQLiteRelationAccess.COVERING
        if upper.startswith("USING INTEGER PRIMARY KEY"):
            return SQLiteRelationAccess.NO_SECONDARY_INDEX
        if upper.startswith("USING PRIMARY KEY"):
            return SQLiteRelationAccess.NO_SECONDARY_INDEX
        if upper.startswith("USING INDEX"):
            if "(UNINDEXED)" in upper:
                return SQLiteRelationAccess.NO_SECONDARY_INDEX
            return SQLiteRelationAccess.LOOKUP
        if upper.startswith("VIRTUAL TABLE"):
            return SQLiteRelationAccess.NO_SECONDARY_INDEX
        return SQLiteRelationAccess.FULL_SCAN


class SQLiteExplainRow(BaseModel):
    """One row from ``EXPLAIN <stmt>`` (SQLite bytecode output).

    Attributes:
        addr:    Program counter address of the opcode.
        opcode:  Name of the virtual machine instruction.
        p1:      First operand.
        p2:      Second operand.
        p3:      Third operand.
        p4:      Optional string or blob operand (None when unused).
        p5:      Flags operand (integer bitmask).
        comment: Human-readable annotation (None when absent).
    """

    addr: int
    opcode: str
    p1: int
    p2: int
    p3: int
    p4: Optional[str]
    p5: int
    comment: Optional[str]


class SQLiteExplainQueryPlanRow(BaseModel):
    """One row from ``EXPLAIN QUERY PLAN <stmt>``.

    Attributes:
        id:      Row identifier (used to create the tree structure).
        parent:  ``id`` of the parent row (0 means top-level).
        notused: Reserved / unused field (always 0 in current SQLite).
        detail:  Human-readable description of the query step.
    """

    id: int
    parent: int
    notused: int
    detail: str


class SQLiteExplainResult(BaseExplainResult):
    """Result of ``EXPLAIN <stmt>`` against a SQLite backend.

    Attributes:
        rows: Typed list of SQLite bytecode rows.

    Index-usage analysis
    --------------------
    :meth:`analyze_index_usage` returns a member of the shared
    :class:`~rhosocial.activerecord.backend.explain.usage.IndexUsage` enum,
    classified from the VDBE bytecode of this plan. The verdict describes how
    the plan steps use a b-tree; when the opcodes cannot settle the question
    the result is ``IndexUsage.UNKNOWN``.

    Cursors, not counts
        The program is read as a set of cursors. Each ``OpenRead`` or
        ``OpenWrite`` row opens a cursor on a b-tree, and that row's P4 operand
        says which b-tree: a ``KeyInfo`` record (``k(...)``) means an index
        b-tree; the table's field count (a bare number such as ``"4"``) or no
        P4 at all means the table's rowid b-tree. P5 is flags, not a kind
        marker -- a ``DISTINCT`` index scan opens the index with ``P5=0`` --
        so counting ``OpenRead`` rows cannot classify a plan.

    Reading a cursor
        ``OpenRead`` is a read of its b-tree. ``OpenWrite`` is a read too when
        the program seeks or steps that cursor: an UPDATE reads the rows it
        rewrites. An index cursor opened only to record a changed row
        (``IdxInsert``) is written, not read, and does not count as index
        access.

    Rules, in precedence order
        1. **No cursor rows** -- ``UNKNOWN``. An empty program (or a plan that
           only writes rows, such as a plain INSERT) carries no evidence about
           tables or indexes; absence of a scan is not a scan.
        2. **A fully scanned table** -- ``FULL_SCAN``. A table cursor is
           scanned when it is stepped (``Rewind``/``Next``) without being
           seeked, or when ``Count`` reads its entry count directly. This
           outranks an index access elsewhere in the program because the
           verdict answers whether the plan avoids full scans at all, and the
           query-plan classifier applies the same precedence.
        3. **An unrecognised cursor** -- ``UNKNOWN``. An open whose P4 is
           neither a ``KeyInfo`` record nor the table's field count could be
           either kind, so no covering or lookup verdict is claimed.
        4. **Index access and no table cursor** -- ``COVERING_INDEX``. Only
           index b-trees are read, so every column comes from an index. A full
           index scan (``DISTINCT``/``ORDER BY`` over the index) is a covering
           access for the same reason: no table cursor is opened.
        5. **Index access and a table cursor** -- ``INDEX_WITH_LOOKUP``. The
           index narrows the rows and the table is still read.
        6. **Anything else** -- ``UNKNOWN``. This is a rowid/clustered access
           (a ``SeekRowid`` equality or a ``SeekGE``/``SeekGT`` range on the
           table cursor), or a write-only plan. A seek on the table's own
           rowid b-tree is not a secondary-index access, so neither
           ``COVERING_INDEX`` nor ``INDEX_WITH_LOOKUP`` is claimed for it.

    Limits
        Cursor numbers are matched across the whole program; a number reused
        for a second b-tree is read as one cursor. ``OpenAutoindex`` is the
        planner's transient index and not one of the cursor opens read here,
        so automatic-index plans are classified by their persistent cursors
        only. A ``WITHOUT ROWID`` table's primary-key b-tree is an index
        b-tree, and bytecode cannot tell it from a secondary index: such a
        table's access is reported as an index access. The query-plan text
        carries the distinction (``USING PRIMARY KEY``), which is why
        :class:`SQLiteExplainQueryPlanResult` keeps it unclassified.
    """

    rows: List[SQLiteExplainRow]

    def analyze_index_usage(self) -> IndexUsage:
        """Return the index-usage pattern inferred from the bytecode.

        Returns:
            The :class:`IndexUsage` member for this plan: ``FULL_SCAN``,
            ``INDEX_WITH_LOOKUP``, ``COVERING_INDEX``, or ``UNKNOWN`` when
            the bytecode cannot be classified.
        """
        cursors = SQLiteCursorInventory.of(self.rows)
        if not cursors.has_opens:
            return IndexUsage.UNKNOWN
        if cursors.scanned:
            return IndexUsage.FULL_SCAN
        if cursors.unrecognised:
            return IndexUsage.UNKNOWN
        if cursors.index_read_cursors:
            if cursors.table_cursors:
                return IndexUsage.INDEX_WITH_LOOKUP
            return IndexUsage.COVERING_INDEX
        return IndexUsage.UNKNOWN

    @property
    def is_full_scan(self) -> bool:
        """True when the query performs a full table scan (no index used)."""
        return self.analyze_index_usage().is_full_scan

    @property
    def is_index_used(self) -> bool:
        """True when at least one index is used (covering or with lookup)."""
        return self.analyze_index_usage().is_index_used

    @property
    def is_covering_index(self) -> bool:
        """True when a covering index satisfies the query without table access."""
        return self.analyze_index_usage().is_covering_index


class SQLiteExplainQueryPlanResult(BaseExplainResult):
    """Result of ``EXPLAIN QUERY PLAN <stmt>`` against a SQLite backend.

    Attributes:
        rows: Typed list of query-plan rows.

    Index-usage analysis
    --------------------
    :meth:`analyze_index_usage` returns a member of the shared
    :class:`~rhosocial.activerecord.backend.explain.usage.IndexUsage` enum,
    classified from the ``detail`` text of each plan row. A plan that carries
    no relation row, or that no row settles, is ``UNKNOWN``.

    Per-relation access
        A ``SCAN`` or ``SEARCH`` row names one relation and the access to it:

        * ``SEARCH <rel> USING COVERING INDEX <idx>`` and ``SCAN <rel> USING
          COVERING INDEX <idx>`` -- covering access: every column comes from
          the index.
        * ``SEARCH <rel> USING INDEX <idx>`` and ``SCAN <rel> USING INDEX
          <idx>`` -- lookup access: the index narrows the rows (a search) or
          is read end to end (an index scan for an ``ORDER BY``), and the
          table is still read for the columns the index does not hold.
        * ``SCAN <rel>`` with no ``USING`` clause -- full scan.
        * ``SEARCH <rel> USING INTEGER PRIMARY KEY (...)`` and ``SEARCH <rel>
          USING PRIMARY KEY (...)`` -- **no secondary index**: the first
          addresses the table's rowid, the second a ``WITHOUT ROWID`` table's
          own primary-key b-tree, which *is* the table's storage. Neither is
          a secondary-index access, so neither is reported as covering or as
          a lookup.
        * ``USING AUTOMATIC COVERING INDEX`` / ``USING AUTOMATIC INDEX`` --
          the planner's transient index, classified by its covering
          capability: it really does satisfy the access from an index created
          for this execution. It is **not** a persistent index and says
          nothing about the schema, so no verdict here means "an index exists
          that could be reused".
        * ``VIRTUAL TABLE INDEX ...`` and a search SQLite marks
          ``(UNINDEXED)`` -- not a b-tree index access this classifier can
          read, so unclassified.

    Structural rows
        Every other row is skipped and decides nothing: ``MULTI-INDEX OR`` and
        its ``INDEX 1``/``INDEX 2`` children (the ``SEARCH`` rows below them
        carry the real access), ``SCALAR SUBQUERY``, ``LIST SUBQUERY``,
        ``CORRELATED SCALAR SUBQUERY``, ``COMPOUND QUERY``, ``LEFT-MOST
        SUBQUERY``, ``MATERIALIZE``, ``CO-ROUTINE``, ``BLOOM FILTER ON ...``,
        and ``USE TEMP B-TREE FOR ORDER BY`` / ``FOR GROUP BY`` / ``FOR
        DISTINCT`` -- a temporary sort b-tree is not index access.

    Precedence
        Access is aggregated per relation, then across relations, in one
        documented order:

        1. any relation fully scanned -- ``FULL_SCAN``. A plan that scans a
           table has not avoided full scans, whatever else it does.
        2. otherwise any relation read with a lookup -- ``INDEX_WITH_LOOKUP``.
           One covering row no longer decides a join or a subquery plan.
        3. otherwise, when every relation is read from a covering index --
           ``COVERING_INDEX``.
        4. otherwise -- ``UNKNOWN``. A relation that is only unclassified
           (rowid, ``WITHOUT ROWID`` primary key, virtual table) leaves the
           question open, and a relation reported both as covering and as
           unclassified is a mixed access rather than a proven covering one.
           An unclassified access does not outrank a classified one on the
           same relation: a ``MULTI-INDEX OR`` plan whose branches seek a
           secondary index and the rowid is still an index-with-lookup plan.

        Every relation row in the plan counts, including rows nested under a
        subquery, a CTE or a compound branch: the verdict is about whether the
        whole plan avoids full scans.
    """

    rows: List[SQLiteExplainQueryPlanRow]

    def analyze_index_usage(self) -> IndexUsage:
        """Return the index-usage pattern inferred from the query-plan text.

        Returns:
            The :class:`IndexUsage` member for this plan: ``FULL_SCAN``,
            ``INDEX_WITH_LOOKUP``, ``COVERING_INDEX``, or ``UNKNOWN`` when
            the plan cannot be classified.
        """
        kinds_by_relation: Dict[str, Set[SQLiteRelationAccess]] = {}
        for row in self.rows:
            parsed = SQLiteQueryPlanAccess.of(row.detail)
            if parsed is None:
                continue
            kinds_by_relation.setdefault(parsed.relation, set()).add(parsed.access)
        if not kinds_by_relation:
            return IndexUsage.UNKNOWN
        relation_verdicts = {self.relation_verdict(kinds) for kinds in kinds_by_relation.values()}
        return self.plan_verdict(relation_verdicts)

    @staticmethod
    def relation_verdict(kinds: Set[SQLiteRelationAccess]) -> IndexUsage:
        """The verdict one relation's access rows settle on.

        A full scan or a lookup decides the relation on its own; a covering
        verdict needs *every* row for the relation to report covering access,
        because a second row reporting rowid or virtual-table access makes the
        access mixed rather than proven.
        """
        if SQLiteRelationAccess.FULL_SCAN in kinds:
            return IndexUsage.FULL_SCAN
        if SQLiteRelationAccess.LOOKUP in kinds:
            return IndexUsage.INDEX_WITH_LOOKUP
        if kinds == {SQLiteRelationAccess.COVERING}:
            return IndexUsage.COVERING_INDEX
        return IndexUsage.UNKNOWN

    @staticmethod
    def plan_verdict(relation_verdicts: Set[IndexUsage]) -> IndexUsage:
        """The verdict the relation verdicts settle on, by precedence."""
        if IndexUsage.FULL_SCAN in relation_verdicts:
            return IndexUsage.FULL_SCAN
        if IndexUsage.INDEX_WITH_LOOKUP in relation_verdicts:
            return IndexUsage.INDEX_WITH_LOOKUP
        if relation_verdicts == {IndexUsage.COVERING_INDEX}:
            return IndexUsage.COVERING_INDEX
        return IndexUsage.UNKNOWN

    @property
    def is_full_scan(self) -> bool:
        """True when the query plan shows a full table scan."""
        return self.analyze_index_usage().is_full_scan

    @property
    def is_index_used(self) -> bool:
        """True when the query plan uses at least one index."""
        return self.analyze_index_usage().is_index_used

    @property
    def is_covering_index(self) -> bool:
        """True when the query plan uses a covering index."""
        return self.analyze_index_usage().is_covering_index


__all__ = [
    "SQLiteCursorInventory",
    "SQLiteCursorKind",
    "SQLiteExplainQueryPlanResult",
    "SQLiteExplainQueryPlanRow",
    "SQLiteExplainResult",
    "SQLiteExplainRow",
    "SQLiteQueryPlanAccess",
    "SQLiteRelationAccess",
]
