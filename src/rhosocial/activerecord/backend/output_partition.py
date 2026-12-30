# src/rhosocial/activerecord/backend/output_partition.py
"""Normalize and analyse partition listings for display.

The backend CLIs report partitions in their own catalogue shapes: MySQL as
one flat row per (partition, subpartition), PostgreSQL as parent/child rows
with a structured bound, a maintenance report as the engine-neutral
``PartitionInfo``.  A terminal view wants one answer from all of them: what
is the method, which partition is current, which future ones are ready, how
do the rows and bytes distribute, and is a hash partition skewed.

This module is the engine-neutral middle: it reads those shapes into one
node tree and computes the facts a formatter draws.  It does no terminal
work, so it can be tested -- and reused by a non-rich formatter -- on its own.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Any, Dict, List, Optional, Sequence, Tuple

_INFINITY = float("inf")
_NEG_INFINITY = float("-inf")

_DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%Y%m%d",
)

_YEAR_RE = re.compile(r"\byear\s*\(", re.IGNORECASE)
_DAYS_RE = re.compile(r"\bto_days\s*\(", re.IGNORECASE)
_SECONDS_RE = re.compile(r"\bto_seconds\s*\(", re.IGNORECASE)

#: A date hiding inside an engine's bound prose.  Oracle writes a HIGH_VALUE
#: as ``TO_DATE(' 2026-12-01 00:00:00', 'SYYYY-MM-DD HH24:MI:SS', ...)``: the
#: value is the first date, the second is the format mask.
_DATE_IN_TEXT_RE = re.compile(r"(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}:\d{2}))?")


@dataclass
class PartitionNode:
    """One partition or subpartition, normalized.

    Attributes:
        name: Partition (or subpartition) name.
        parent: Containing partition name, when the row is nested.
        method: Strategy word, upper-cased (``RANGE``, ``LIST``, ``HASH``,
            ``KEY``), when the catalogue names one.
        expression: The key expression the strategy applies to.
        boundary: Boundary text as the server spelled it.
        lower: Parsed lower bound, when the catalogue reports one.
        upper: Parsed upper bound, when the catalogue reports one.
        rows: Row estimate the catalogue gives for this row alone.
        data_size: Bytes of row storage.
        index_size: Bytes of index storage.
        order: Catalogue order, so the display keeps the server's sequence.
        level: Nesting depth: 1 for a partition, 2 for a subpartition.
        children: Subpartitions whose parent is this node.
    """

    name: str
    parent: Optional[str] = None
    method: Optional[str] = None
    expression: Optional[str] = None
    boundary: Optional[str] = None
    lower: Any = None
    upper: Any = None
    rows: Optional[int] = None
    data_size: Optional[int] = None
    index_size: Optional[int] = None
    order: int = 0
    level: int = 1
    children: List["PartitionNode"] = field(default_factory=list)

    @property
    def size(self) -> Optional[int]:
        """Own bytes, or the children's when the row has no bytes itself."""
        if self.data_size is not None or self.index_size is not None:
            return (self.data_size or 0) + (self.index_size or 0)
        if self.children:
            sizes = [child.size for child in self.children if child.size is not None]
            return sum(sizes) if sizes else None
        return None

    @property
    def display_rows(self) -> Optional[int]:
        """Own row estimate, or the children's sum for a group header."""
        if self.rows is not None:
            return self.rows
        if self.children:
            counts = [
                child.display_rows for child in self.children if child.display_rows is not None
            ]
            return sum(counts) if counts else None
        return None

    @property
    def is_max_bound(self) -> bool:
        """Whether the partition ends at MAXVALUE (a catch-all, not a period)."""
        return bool(self.upper == _INFINITY)


@dataclass
class PartitionView:
    """The facts a formatter needs, computed once from a listing.

    Attributes:
        nodes: Top-level partitions in catalogue order, with children.
        method: Strategy word shared by the listing, upper-cased.
        expression: Key expression shared by the listing.
        scale: Unit of a temporal RANGE key (``year``, ``days``,
            ``seconds`` or ``date``), or ``None`` when the bounds cannot be
            compared with "now".
        current: Name of the partition that holds "now", when determinate.
        future: Names of partitions whose range starts after "now".
        missing_future: Whether no future partition is prepared, so the next
            period would land in a catch-all or fail.
        total_rows: Sum of the top-level row estimates.
        total_size: Sum of the top-level byte estimates.
        skew: Largest partition's row count over the mean of every
            partition, when there are at least two and any rows at all.
        skew_partition: The partition that carries the largest count.
        leaf_count: Number of rows in the listing, subpartitions included.
    """

    nodes: List[PartitionNode] = field(default_factory=list)
    method: Optional[str] = None
    expression: Optional[str] = None
    scale: Optional[str] = None
    current: Optional[str] = None
    future: List[str] = field(default_factory=list)
    missing_future: bool = False
    total_rows: int = 0
    total_size: int = 0
    skew: Optional[float] = None
    skew_partition: Optional[str] = None
    leaf_count: int = 0

    @property
    def partition_count(self) -> int:
        return len(self.nodes)

    @property
    def has_children(self) -> bool:
        return any(node.children for node in self.nodes)

    @property
    def is_hash(self) -> bool:
        return self.method in ("HASH", "KEY", "LINEAR HASH", "LINEAR KEY")


def _as_text(value: Any) -> Optional[str]:
    if value is None:
        return None
    return str(value)


def _parse_bound(raw: Any) -> Any:
    """Parse a bound as a number, date, or leave it as text.

    ``MAXVALUE`` becomes positive infinity and ``MINVALUE`` negative
    infinity so a range comparison needs no special case at every use.
    """
    if raw is None:
        return None
    if isinstance(raw, (int, float, date, datetime)):
        return raw
    text = str(raw).strip().strip("'\"")
    if not text:
        return None
    upper = text.upper()
    if upper == "MAXVALUE":
        return _INFINITY
    if upper == "MINVALUE":
        return _NEG_INFINITY
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        pass
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    match = _DATE_IN_TEXT_RE.search(text)
    if match:
        candidate = match.group(1)
        if match.group(2):
            candidate += " " + match.group(2)
        for fmt in _DATE_FORMATS:
            try:
                return datetime.strptime(candidate, fmt)
            except ValueError:
                continue
    return text


def _bound_text(raw: Any) -> Optional[str]:
    if raw is None:
        return None
    if isinstance(raw, float) and raw == _INFINITY:
        return "MAXVALUE"
    if isinstance(raw, float) and raw == _NEG_INFINITY:
        return "MINVALUE"
    return str(raw)


def _bound_value(value: Any) -> str:
    """One bound as a short value, parsing the engine's prose when possible.

    Oracle's ``TO_DATE(...)`` and MySQL's quoted dates say the same thing at
    very different lengths; the column is narrow, so a parsed value is
    printed instead of the server's spelling.  Unparseable text stays as the
    server wrote it.
    """
    parsed = _parse_bound(value)
    if isinstance(parsed, float) and parsed == _INFINITY:
        return "MAXVALUE"
    if isinstance(parsed, datetime):
        if parsed.hour == parsed.minute == parsed.second == 0:
            return f"{parsed:%Y-%m-%d}"
        return f"{parsed:%Y-%m-%d %H:%M:%S}"
    if isinstance(parsed, date):
        return f"{parsed:%Y-%m-%d}"
    if isinstance(parsed, (int, float)):
        return str(parsed)
    text = (_bound_text(value) or "").strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
        text = text[1:-1]
    return text


def _range_text(description: Any) -> str:
    value = _bound_value(description)
    if value.upper() == "MAXVALUE":
        return "MAXVALUE"
    return f"< {value}"


def _list_text(description: Any) -> str:
    text = _bound_text(description) or ""
    return f"= {{{text}}}"


def _normalize_method(value: Any) -> Optional[str]:
    text = _as_text(value)
    return text.upper() if text else None


def _row_size(record: Dict[str, Any]) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    """Return ``(rows, data_size, index_size)`` from any catalogue shape."""
    rows = record.get("table_rows")
    if rows is None:
        rows = record.get("row_count")
    data_size = record.get("data_length")
    index_size = record.get("index_length")
    size = record.get("size_bytes")
    if size is not None and data_size is None and index_size is None:
        data_size = size
    return (
        int(rows) if isinstance(rows, (int, float)) else None,
        int(data_size) if isinstance(data_size, (int, float)) else None,
        int(index_size) if isinstance(index_size, (int, float)) else None,
    )


def _node_from_record(record: Dict[str, Any], order: int) -> PartitionNode:
    subpartition = record.get("subpartition_name")
    if subpartition:
        name = str(subpartition)
        parent = _as_text(record.get("partition_name"))
    else:
        name = _as_text(record.get("partition_name")) or _as_text(record.get("name")) or "?"
        parent = _as_text(record.get("parent"))

    method = _normalize_method(
        record.get("partition_method") or record.get("method") or record.get("strategy")
    )
    expression = _as_text(
        record.get("partition_expression")
        or record.get("key_expression")
        or record.get("expression")
    )
    if expression is None and record.get("key_columns"):
        columns = record.get("key_columns")
        if isinstance(columns, (list, tuple)):
            expression = ", ".join(str(column) for column in columns)

    lower = upper = None
    bound = record.get("bound")
    boundary = _as_text(bound) if not isinstance(bound, dict) else None
    if isinstance(bound, dict):
        lower = bound.get("lower")
        upper = bound.get("upper")
        values = bound.get("values")
        modulus = bound.get("modulus")
        remainder = bound.get("remainder")
        # A compact interval beats the server's prose: PostgreSQL's own
        # ``FOR VALUES FROM (...) TO (...)`` is longer than the column and
        # hides the upper bound exactly where it matters.
        if lower is not None or upper is not None:
            boundary = f"[{lower if lower is not None else 'MIN'}, {upper if upper is not None else 'MAX'})"
        else:
            boundary = _as_text(bound.get("text"))
        if boundary is None:
            if values:
                boundary = "= {" + ", ".join(str(value) for value in values) + "}"
            elif modulus is not None:
                boundary = f"mod {modulus} = {remainder}"
    elif bound is not None and not isinstance(bound, str):
        upper = _parse_bound(bound)

    # A maintenance listing flattens the bound into top-level keys
    # (``_list_payload``: name, lower, upper, values, stats). Read them the
    # same way as a nested bound so every backend's shape lands in one node.
    flat_lower = record.get("lower")
    flat_upper = record.get("upper")
    flat_values = record.get("values")
    if lower is None:
        lower = flat_lower
    if upper is None:
        upper = flat_upper

    description = record.get("partition_description")
    if description is not None:
        parsed = _parse_bound(description)
        if method == "RANGE":
            upper = parsed
            boundary = _range_text(description)
        elif method == "LIST":
            boundary = _list_text(description)

    if boundary is None and (flat_upper is not None or flat_values):
        if flat_values:
            listed = (
                ", ".join(str(value) for value in flat_values)
                if isinstance(flat_values, (list, tuple))
                else str(flat_values)
            )
            boundary = "= {" + listed + "}"
        elif method == "RANGE":
            boundary = _range_text(flat_upper)
        elif method == "LIST":
            boundary = _list_text(flat_upper)
        elif str(flat_upper) == name:
            # ClickHouse names a partition after its value, so the identity is
            # not a range: show the value the name stands for.
            boundary = f"= {flat_upper}"
        else:
            boundary = _as_text(flat_upper)

    if boundary is None and method == "RANGE" and lower is not None:
        # SQL Server's trailing partition has a lower boundary and no upper
        # one; saying so is better than an empty cell.
        boundary = f"[{_bound_value(lower)}, MAX)"

    rows, data_size, index_size = _row_size(record)
    level = record.get("level")
    if level is None:
        level = 2 if subpartition else 1
    return PartitionNode(
        name=name,
        parent=parent,
        method=method,
        expression=expression,
        boundary=boundary,
        lower=_parse_bound(lower),
        upper=(
            _parse_bound(upper)
            if upper is not None
            else _parse_bound(record.get("partition_upper"))
        ),
        rows=rows,
        data_size=data_size,
        index_size=index_size,
        order=order,
        level=int(level),
    )


def _detect_scale(expression: Optional[str], uppers: Sequence[Any]) -> Optional[str]:
    """Decide the unit a RANGE bound is expressed in, when it is temporal.

    A YEAR() key stores a year, TO_DAYS() a day number, TO_SECONDS() a second
    number, and a date column stores a date.  Anything else -- an id, a
    string -- has no "now" to compare against, and is left alone rather
    than guessed at.
    """
    text = expression or ""
    if _YEAR_RE.search(text):
        return "year"
    if _DAYS_RE.search(text):
        return "days"
    if _SECONDS_RE.search(text):
        return "seconds"
    if any(isinstance(upper, (date, datetime)) for upper in uppers if upper is not None):
        return "date"
    return None


def _now_unit(scale: str, now: datetime) -> Any:
    if scale == "year":
        return now.year
    if scale == "days":
        # MySQL's TO_DAYS counts from year 0; Python's ordinal from year 1.
        return now.date().toordinal() + 365
    if scale == "seconds":
        midnight = datetime.combine(now.date(), time.min)
        return (now.date().toordinal() + 365) * 86400 + int((now - midnight).total_seconds())
    return now


def _to_unit(value: Any, scale: str) -> Any:
    """Convert one parsed bound into the same unit as :func:`_now_unit`."""
    if value is None:
        return None
    if isinstance(value, float) and value in (_INFINITY, _NEG_INFINITY):
        return value
    if scale == "year":
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
    if scale in ("days", "seconds"):
        if isinstance(value, (date, datetime)):
            day = value.date() if isinstance(value, datetime) else value
            days = day.toordinal() + 365
            if scale == "days":
                return days
            extra = 0
            if isinstance(value, datetime):
                extra = value.hour * 3600 + value.minute * 60 + value.second
            return days * 86400 + extra
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
    # date scale: compare as datetimes
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time.min)
    if isinstance(value, str):
        for fmt in _DATE_FORMATS:
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue
    return None


def _sort_key(node: PartitionNode) -> int:
    return node.order


def _at_or_below(value: Any, now: Any) -> bool:
    """Compare a bound with "now" without mixing infinity and datetime.

    An open lower bound is a float infinity while a date bound is a
    datetime; comparing them raises.  Infinity is answered by identity
    first, and only the remaining values are compared.
    """
    if value == _NEG_INFINITY:
        return True
    if value == _INFINITY:
        return False
    return bool(value <= now)


def _above(value: Any, now: Any) -> bool:
    if value == _INFINITY:
        return True
    if value == _NEG_INFINITY:
        return False
    return bool(value > now)


def build_partition_view(
    records: Sequence[Dict[str, Any]],
    now: Optional[datetime] = None,
) -> PartitionView:
    """Normalize a partition listing and compute the display facts.

    Args:
        records: Serialized partition records from any backend CLI.
        now: Clock to compare temporal bounds against; injectable so a
            test does not depend on the day it runs.

    Returns:
        A :class:`PartitionView`; empty when *records* is empty.
    """
    now = now or datetime.now()
    view = PartitionView()
    if not records:
        return view

    nodes = [_node_from_record(record, order) for order, record in enumerate(records)]
    view.leaf_count = len(nodes)
    by_name = {node.name: node for node in nodes}

    roots: List[PartitionNode] = []
    # A listing may name a parent that has no row of its own: MySQL reports
    # one row per subpartition and never a row for the partition containing
    # them.  The group header is therefore synthesized from its first child,
    # so the children stay nested instead of being flattened into roots.
    synthetic: Dict[str, PartitionNode] = {}
    for node in nodes:
        if not node.parent:
            roots.append(node)
            continue
        parent = by_name.get(node.parent)
        if parent is None and node.level < 2:
            # The parent is the target table, not a partition: a PostgreSQL
            # child names its table as parent, and the table is not a row of
            # the tree.  Keep the child at the top rather than inventing a
            # group row for the table.
            roots.append(node)
            continue
        if parent is None:
            parent = synthetic.get(node.parent)
            if parent is None:
                parent = PartitionNode(
                    name=node.parent,
                    method=node.method,
                    expression=node.expression,
                    order=node.order - 1,
                    level=node.level - 1,
                )
                synthetic[node.parent] = parent
        if parent.upper is None and node.upper is not None:
            # Subpartition rows repeat the parent's bound; the group header
            # needs it to answer "which partition is current".
            parent.upper = node.upper
            parent.lower = node.lower
            parent.boundary = node.boundary
        parent.children.append(node)
    roots.extend(synthetic.values())
    roots.sort(key=_sort_key)
    view.nodes = roots

    for node in roots:
        if node.method and not view.method:
            view.method = node.method
        if node.expression and not view.expression:
            view.expression = node.expression
    if view.method is None:
        for node in roots:
            for child in node.children:
                if child.method:
                    view.method = child.method
                    break

    view.total_rows = sum(node.display_rows or 0 for node in roots)
    view.total_size = sum(node.size or 0 for node in roots)

    _derive_open_bounds(roots)

    if view.method == "RANGE":
        _analyse_range(view, roots, now)
    elif view.is_hash:
        _analyse_hash(view, roots)
    else:
        _analyse_hash(view, roots)

    return view


def _derive_open_bounds(roots: Sequence[PartitionNode]) -> None:
    """Fill each RANGE partition's implicit lower bound and label an open end.

    SQL Server, Oracle and MySQL only report the upper boundary; the lower
    one is the previous partition's upper.  A trailing partition with no
    upper boundary is open-ended, and ``[lower, MAX)`` says that where an
    empty cell would not.
    """
    previous: Any = None
    for node in roots:
        if node.method == "RANGE":
            if node.lower is None and previous is not None:
                node.lower = previous
            if node.boundary is None and node.upper is None and node.lower is not None:
                node.boundary = f"[{_bound_value(node.lower)}, MAX)"
        if node.upper is not None:
            previous = node.upper


def _analyse_range(view: PartitionView, roots: Sequence[PartitionNode], now: datetime) -> None:
    uppers = [node.upper for node in roots]
    view.scale = _detect_scale(view.expression, uppers)
    if view.scale is None:
        return

    now_unit = _now_unit(view.scale, now)
    previous: Any = _NEG_INFINITY
    current: Optional[str] = None
    overdue = False
    bounded_future = False
    for node in roots:
        lower = node.lower if node.lower is not None else previous
        lower_unit = _to_unit(lower, view.scale)
        upper_unit = _to_unit(node.upper, view.scale)
        if lower_unit is None:
            lower_unit = _NEG_INFINITY
        if upper_unit is None:
            upper_unit = _INFINITY
        if _at_or_below(lower_unit, now_unit) and _above(upper_unit, now_unit) and current is None:
            current = node.name
        if _above(lower_unit, now_unit):
            if upper_unit != _INFINITY:
                view.future.append(node.name)
                bounded_future = True
            elif node.upper is None:
                # An open-ended trailing partition is a real future target,
                # but it is not a prepared boundary: everything past its
                # lower bound lands there.
                view.future.append(node.name)
        # A MAXVALUE partition is a safety net, not a prepared period: rows
        # that miss every dated partition land there, which is exactly what
        # "the next partition is not ready" means.
        previous = upper_unit
        if not _above(upper_unit, now_unit):
            overdue = True
    view.current = current
    last_upper = _to_unit(roots[-1].upper, view.scale) if roots else None
    if last_upper is None:
        last_upper = _INFINITY
    if current is not None:
        view.missing_future = not bounded_future
    elif overdue and last_upper != _INFINITY:
        view.missing_future = True


def _analyse_hash(view: PartitionView, roots: Sequence[PartitionNode]) -> None:
    counts = [
        (node.display_rows or 0, node.name) for node in roots if node.display_rows is not None
    ]
    if len(counts) < 2:
        return
    total = sum(count for count, _name in counts)
    if total <= 0:
        return
    # Every partition is the denominator, empty ones included: a hash that
    # puts all rows in one of eight buckets is eight times skewed, and
    # averaging only the two non-empty buckets would hide that.
    mean = total / len(counts)
    largest, name = max(counts)
    view.skew = largest / mean
    view.skew_partition = name
