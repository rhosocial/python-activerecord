# src/rhosocial/activerecord/backend/output_rich.py
"""Rich-backed output provider.

The provider is shared by every backend CLI, so it is also the one place
where a presentation decision can be made once for all of them.  Three
shapes are recognised and formatted specially:

* an ordinary list of records -- a table whose columns keep their natural
  width when they can and are capped when they cannot, or a transposed
  view when there are many columns and few records;
* an EXPLAIN result -- the engine's plan text (PostgreSQL ``QUERY PLAN``,
  MySQL tree output), MySQL's twelve-column tabular plan, or SQLite's
  opcode listing;
* a partition listing -- the ordinary table plus a share bar, because the
  one thing a partition listing is read for is where the bytes went.

Recognition is by shape (the column names a family always carries), and
callers can override it with ``kind=``.  Anything not recognised falls
back to the plain table, so no output becomes unreachable.
"""

import json
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from rich import box
from rich.cells import cell_len
from rich.console import Console
from rich.json import JSON
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.tree import Tree

from .output_abc import OutputProvider
from .output_partition import PartitionNode, PartitionView, build_partition_view

# Rich output constants
ERROR_TITLE = "[bold red]Error[/bold red]"

#: A cell never grows past this many characters; a caller that needs the
#: whole value has JSON/CSV, which are not lossy.
_MAX_CELL_WIDTH = 48

#: A column never shrinks below this, unless the terminal is narrower than
#: the columns can fit -- then the fair share wins and values are elided.
_MIN_CELL_WIDTH = 6

#: At or above this many columns, with few enough records, the table is
#: transposed.  A 16-column, 3-row listing read as a table is 16 slivers of
#: eight characters; read sideways it is 16 rows of three comfortable
#: fields.
_TRANSPOSE_COLUMN_THRESHOLD = 10
_TRANSPOSE_ROW_LIMIT = 8

#: A single record with at least this many fields is printed vertically
#: (field / value), the shape ``\\G`` gives in a SQL shell.
_RECORD_FIELD_THRESHOLD = 4

#: Width of the inline bars.
_BAR_WIDTH = 18

#: Characters used for the bars.  ASCII output keeps to ASCII.
_BAR_FULL = "\u2588"  # █
_BAR_EMPTY = "\u2591"  # ░
_BAR_FULL_ASCII = "#"
_BAR_EMPTY_ASCII = "-"

_EXPLAIN_TEXT_COLUMNS = {"QUERY PLAN", "EXPLAIN"}
_EXPLAIN_TABULAR_COLUMNS = {"id", "select_type", "table", "type"}
_EXPLAIN_SQLITE_COLUMNS = {"addr", "opcode"}
_EXPLAIN_SQLITE_QUERY_PLAN_COLUMNS = {"id", "parent", "detail"}

_PARTITION_COLUMNS = {"partition_name", "name", "subpartition_name"}
_PARTITION_MARKERS = {
    "method",
    "partition_method",
    "partition_expression",
    "partition_description",
    "subpartition_name",
    "strategy",
    "bound",
    "key_columns",
}

_COST_RE = re.compile(r"\(cost=([\d.]+)\.\.([\d.]+)\s+rows=(\d+)\s+width=(\d+)\)")
_ROWS_RE = re.compile(r"rows=(\d+)")


def _shorten(value: str, limit: int = _MAX_CELL_WIDTH) -> str:
    """Shorten the middle, not the tail, so a path keeps its file name."""
    if cell_len(value) <= limit:
        return value
    head = max(1, limit * 2 // 3)
    tail = max(1, limit - head - 1)
    return value[:head] + "\u2026" + value[-tail:]


def _compact(value: Any, depth: int = 0) -> str:
    """A one-line summary of a nested value.

    Introspection records carry empty lists and small maps in every row;
    printed in full they are noise, and printed as ``[]``/``{}`` they at
    least say "nothing here".
    """
    if depth >= 2:
        return "\u2026"
    if isinstance(value, dict):
        if not value:
            return "{}"
        items = list(value.items())[:3]
        body = ", ".join(f"{k}={_compact(v, depth + 1)}" for k, v in items)
        more = f", +{len(value) - 3}" if len(value) > 3 else ""
        return "{" + body + more + "}"
    if isinstance(value, (list, tuple, set)):
        opening, closing = ("(", ")") if isinstance(value, tuple) else ("[", "]")
        if not value:
            return opening + closing
        items = list(value)[:3]
        body = ", ".join(_compact(v, depth + 1) for v in items)
        more = f", +{len(value) - 3}" if len(value) > 3 else ""
        return opening + body + more + closing
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _plain(value: Any) -> str:
    """The cell text for a value, before styling."""
    if isinstance(value, (dict, list, tuple, set)):
        return _compact(value)
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _styled(value: Any) -> Text:
    """Cell text with a style that says what kind of value it is.

    The colours are semantic, not decorative: NULL is dim, a boolean is
    green or red, a number is cyan, an empty container is dim.  A reader
    scanning a long listing can then tell a missing fact from a zero.
    """
    text = Text(_plain(value))
    if value is None:
        text.stylize("dim italic")
    elif isinstance(value, bool):
        text.stylize("green" if value else "red")
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        text.stylize("cyan")
    elif isinstance(value, (dict, list, tuple, set)) and not value:
        text.stylize("dim")
    elif isinstance(value, str) and value == "":
        text.stylize("dim")
    return text


def _allocate_widths(desired: Sequence[int], budget: int) -> List[int]:
    """Water-filling: short columns keep their width, the rest share.

    Giving every column an equal share is what makes a 22-column listing
    unreadable -- the ``name`` column is as wide as the ``charset`` column
    even though one needs four characters and the other twenty.  Columns
    that want less than the fair share are satisfied first; what they leave
    is redistributed among the others.
    """
    widths = [0] * len(desired)
    remaining = max(budget, len(desired) * _MIN_CELL_WIDTH)
    pending = list(range(len(desired)))
    while pending:
        fair = max(_MIN_CELL_WIDTH, remaining // len(pending))
        small = [i for i in pending if desired[i] <= fair]
        if not small:
            for i in pending:
                widths[i] = fair
            break
        for i in small:
            widths[i] = desired[i]
            remaining -= desired[i]
            pending.remove(i)
    return widths


#: Eighth-width blocks, so a bar ends on a partially filled cell instead of
#: rounding a 12% share up to a whole block.
_PARTIAL_BLOCKS = ("", "\u258f", "\u258e", "\u258d", "\u258c", "\u258b", "\u258a", "\u2589")


def _bar(fraction: float, width: int = _BAR_WIDTH, ascii: bool = False) -> str:
    fraction = 0.0 if fraction < 0 else (1.0 if fraction > 1 else fraction)
    if ascii:
        filled = int(round(fraction * width))
        return _BAR_FULL_ASCII * filled + _BAR_EMPTY_ASCII * (width - filled)
    exact = fraction * width
    full = int(exact)
    if full >= width:
        return _BAR_FULL * width
    piece = int(round((exact - full) * 8))
    if piece >= 8:
        full += 1
        piece = 0
    if full >= width:
        return _BAR_FULL * width
    tail = _PARTIAL_BLOCKS[piece] if piece else ""
    return _BAR_FULL * full + tail + _BAR_EMPTY * (width - full - (1 if piece else 0))


def _human_size(size: Optional[float]) -> str:
    if size is None:
        return "-"
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(size)
    for unit in units:
        if value < 1024:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{value:.1f} PB"


class RichOutputProvider(OutputProvider):
    """Output provider using the rich library for formatted output."""

    def __init__(self, console: Console, ascii_borders: bool = False):
        self.console = console
        self.ascii_borders = ascii_borders
        self.box_style = box.ASCII if ascii_borders else box.ROUNDED

    # ------------------------------------------------------------------
    # Simple messages
    # ------------------------------------------------------------------

    def display_query(self, query: str, is_async: bool) -> None:
        mode = "asynchronous" if is_async else "synchronous"
        self.console.print(f"Executing {mode} query: [bold cyan]{query}[/bold cyan]")

    def display_success(self, affected_rows: int, duration: float) -> None:
        self.console.print(
            f"[bold green]Query executed successfully.[/bold green] "
            f"Affected rows: [bold cyan]{affected_rows}[/bold cyan], "
            f"Duration: [bold cyan]{duration:.4f}s[/bold cyan]"
        )

    def display_no_data(self) -> None:
        self.console.print("[yellow]No data returned for table output.[/yellow]")

    def display_no_result_object(self) -> None:
        self.console.print(
            "[yellow]Query executed, but no result object returned for table output.[/yellow]"
        )

    def display_connection_error(self, error: Exception) -> None:
        self.console.print(
            Panel(
                f"[bold]Database Connection Error[/bold]\n[red]{error}[/red]",
                title=ERROR_TITLE,
                border_style="red",
            )
        )

    def display_query_error(self, error: Exception) -> None:
        self.console.print(
            Panel(
                f"[bold]Database Query Error[/bold]\n[red]{error}[/red]",
                title=ERROR_TITLE,
                border_style="red",
            )
        )

    def display_unexpected_error(self, error: Exception, is_async: bool) -> None:
        mode = "asynchronous" if is_async else "synchronous"
        self.console.print(
            Panel(
                f"[bold]An unexpected error occurred during {mode} execution[/bold]\n[red]{error}[/red]",
                title=ERROR_TITLE,
                border_style="red",
            )
        )

    def display_disconnect(self, is_async: bool) -> None:
        mode = "asynchronous" if is_async else "synchronous"
        self.console.print(f"[dim]Disconnected from database ({mode}).[/dim]")

    def display_greeting(self) -> None:
        self.console.print(
            "[bold green]Rich library detected. Using beautified table output.[/bold green]"
        )

    # ------------------------------------------------------------------
    # Results
    # ------------------------------------------------------------------

    def display_results(self, data: List[Dict[str, Any]], **kwargs: Any) -> None:
        use_ascii = bool(kwargs.get("use_ascii", False))
        title = kwargs.get("title")
        kind = kwargs.get("kind") or self._detect_kind(data)

        if not isinstance(data, list) or not all(isinstance(i, dict) for i in data):
            self.console.print(data)
            return

        if not data:
            self.display_no_data()
            return

        if kind == "explain":
            self.display_explain(data, title=title, use_ascii=use_ascii)
            return
        if kind == "partitions":
            self.display_partitions(data, title=title, use_ascii=use_ascii)
            return

        self._display_records(data, title=title, use_ascii=use_ascii)

    def print_table(self, rows: List[Dict[str, Any]], title: str, columns: List[str]) -> None:
        """Print a table with the given rows and columns.

        Args:
            rows: List of dictionaries containing row data.
            title: Title to display above the table.
            columns: List of column keys to display.
        """
        if not rows:
            self.console.print(f"[yellow]No data for {title}.[/yellow]")
            return
        ordered = [{column: row.get(column) for column in columns} for row in rows]
        self._display_records(ordered, title=title, use_ascii=self.ascii_borders)

    # ------------------------------------------------------------------
    # Shape recognition
    # ------------------------------------------------------------------

    @staticmethod
    def _detect_kind(data: List[Dict[str, Any]]) -> Optional[str]:
        if not data:
            return None
        keys = set(data[0])
        if keys & _EXPLAIN_TEXT_COLUMNS:
            return "explain"
        if _EXPLAIN_TABULAR_COLUMNS <= keys:
            return "explain"
        if _EXPLAIN_SQLITE_COLUMNS <= keys:
            return "explain"
        if _EXPLAIN_SQLITE_QUERY_PLAN_COLUMNS <= keys and "detail" in keys:
            return "explain"
        if keys & _PARTITION_COLUMNS and keys & _PARTITION_MARKERS:
            return "partitions"
        return None

    # ------------------------------------------------------------------
    # Ordinary records
    # ------------------------------------------------------------------

    @staticmethod
    def _prune_empty_columns(data: List[Dict[str, Any]], headers: Sequence[str]) -> List[str]:
        """Drop columns that are empty in every row.

        Introspection records carry the full model even when a field does
        not apply: ``columns``/``indexes``/``foreign_keys`` are all ``[]``
        in a table listing, ``auto_increment`` is ``None``.  Printed, they
        are columns of noise that squeeze the fields that differ.  JSON and
        CSV still carry them, so nothing is lost from the machine-readable
        output.
        """

        def is_empty(value: Any) -> bool:
            return value is None or value == "" or value == [] or value == {} or value == ()

        kept = [header for header in headers if any(not is_empty(row.get(header)) for row in data)]
        return kept or list(headers)

    def _display_records(
        self, data: List[Dict[str, Any]], title: Optional[str], use_ascii: bool
    ) -> None:
        headers = self._prune_empty_columns(data, list(data[0].keys()))
        if len(data) == 1 and len(headers) >= _RECORD_FIELD_THRESHOLD:
            record = {header: data[0].get(header) for header in headers}
            self._display_record(record, title=title, use_ascii=use_ascii)
            return
        if len(headers) >= _TRANSPOSE_COLUMN_THRESHOLD and 1 < len(data) <= _TRANSPOSE_ROW_LIMIT:
            self._display_transposed(data, headers, title=title, use_ascii=use_ascii)
            return
        self._display_table(data, headers, title=title, use_ascii=use_ascii)

    @property
    def _console_width(self) -> int:
        """Terminal width, or a sane default when the console is a stub.

        The offline CLI tests stand a ``MagicMock`` in for the console; an
        attribute that is not an int must not leak into the width arithmetic.
        """
        width = getattr(self.console, "width", None)
        return width if isinstance(width, int) and width > 0 else 80

    def _display_table(
        self,
        data: List[Dict[str, Any]],
        headers: Sequence[str],
        title: Optional[str],
        use_ascii: bool,
    ) -> None:
        self._print_title(title, len(data), len(headers))

        table = Table(
            show_header=True,
            header_style="bold magenta",
            box=box.ASCII if use_ascii else self.box_style,
            pad_edge=False,
        )

        desired = []
        numeric = []
        for header in headers:
            natural = cell_len(str(header))
            values = [row.get(header) for row in data]
            for row in data:
                natural = max(natural, min(cell_len(_plain(row.get(header))), _MAX_CELL_WIDTH))
            desired.append(min(natural, _MAX_CELL_WIDTH))
            numeric.append(
                all(
                    isinstance(value, (int, float)) and not isinstance(value, bool)
                    for value in values
                    if value is not None
                )
            )

        widths = _allocate_widths(desired, max(20, self._console_width - (len(headers) * 3 + 1)))

        for header, width, is_number in zip(headers, widths, numeric):
            table.add_column(
                header,
                width=width,
                style="dim",
                no_wrap=True,
                overflow="ellipsis",
                justify="right" if is_number else "left",
            )

        for row in data:
            table.add_row(*[_styled(row.get(header)) for header in headers])

        self.console.print(table)

    def _display_record(
        self, record: Dict[str, Any], title: Optional[str], use_ascii: bool
    ) -> None:
        self._print_title(title, 1, len(record))
        table = Table(
            show_header=True,
            header_style="bold magenta",
            box=box.ASCII if use_ascii else self.box_style,
            pad_edge=False,
        )
        table.add_column("field", style="bold", no_wrap=True)
        table.add_column("value", overflow="fold")
        for key, value in record.items():
            table.add_row(key, _styled(value))
        self.console.print(table)

    def _display_transposed(
        self,
        data: List[Dict[str, Any]],
        headers: Sequence[str],
        title: Optional[str],
        use_ascii: bool,
    ) -> None:
        """Fields down, records across: the readable shape for wide lists."""
        self._print_title(title, len(data), len(headers))
        table = Table(
            show_header=True,
            header_style="bold magenta",
            box=box.ASCII if use_ascii else self.box_style,
            pad_edge=False,
        )
        table.add_column("field", style="bold", no_wrap=True)
        for index in range(len(data)):
            table.add_column(f"#{index + 1}", overflow="fold")

        for header in headers:
            table.add_row(header, *[_styled(row.get(header)) for row in data])
        self.console.print(table)

    def _print_title(self, title: Optional[str], rows: int, columns: int) -> None:
        if title:
            self.console.print(f"\n[bold cyan]{title}[/bold cyan]")
        self.console.print(
            f"[dim]{rows} row{'s' if rows != 1 else ''} \u00b7 {columns} column{'s' if columns != 1 else ''}[/dim]"
        )

    # ------------------------------------------------------------------
    # EXPLAIN
    # ------------------------------------------------------------------

    def display_explain(
        self,
        data: List[Dict[str, Any]],
        title: Optional[str] = None,
        use_ascii: bool = False,
    ) -> None:
        """Format a plan in whichever shape the engine returned it."""
        keys = set(data[0]) if data else set()
        if "QUERY PLAN" in keys or "EXPLAIN" in keys:
            column = "QUERY PLAN" if "QUERY PLAN" in keys else "EXPLAIN"
            self._display_plan_text(data, column, title=title, use_ascii=use_ascii)
            return
        if _EXPLAIN_SQLITE_COLUMNS <= keys:
            self._display_sqlite_opcodes(data, title=title, use_ascii=use_ascii)
            return
        if _EXPLAIN_SQLITE_QUERY_PLAN_COLUMNS <= keys and "detail" in keys:
            self._display_sqlite_query_plan(data, title=title, use_ascii=use_ascii)
            return
        self._display_mysql_tabular(data, title=title, use_ascii=use_ascii)

    def _display_plan_text(
        self,
        data: List[Dict[str, Any]],
        column: str,
        title: Optional[str],
        use_ascii: bool,
    ) -> None:
        lines = [str(row.get(column) or "") for row in data]
        joined = "\n".join(lines).strip()
        if joined.startswith(("{", "[")):
            try:
                payload = json.loads(joined)
            except ValueError:
                payload = None
            if payload is not None:
                # MySQL's FORMAT=JSON is one plan document, not a plan
                # line: colour it as JSON rather than wrapping it in a tree.
                self._print_title(title, len(lines), 1)
                self.console.print(JSON.from_data(payload))
                return

        rows = [int(m.group(1)) for line in lines for m in [_ROWS_RE.search(line)] if m]
        row_max = max(rows) if rows else 0

        self._print_title(title, len(lines), 1)
        root = Tree(Text("plan", style="bold"))
        stack: List[Tuple[int, Tree]] = [(-1, root)]
        for line in lines:
            if not line.strip():
                continue
            indent = len(line) - len(line.lstrip(" "))
            label = self._plan_line(line.strip(), row_max, use_ascii)
            while stack and indent <= stack[-1][0]:
                stack.pop()
            parent = stack[-1][1] if stack else root
            stack.append((indent, parent.add(label)))
        self.console.print(root)

    def _plan_line(self, line: str, row_max: int, use_ascii: bool) -> Text:
        """One plan line, keyword-coloured, with a rows bar when stated."""
        text = Text()
        match = _COST_RE.search(line)
        body = line[: match.start()].rstrip() if match else line
        self._append_coloured(text, body)

        if match:
            rows = int(match.group(3))
            text.append("  ")
            text.append(f"cost={match.group(1)}..{match.group(2)} ", style="dim")
            text.append(f"rows={rows} ", style="yellow")
            if row_max:
                text.append(_bar(rows / row_max, ascii=use_ascii), style="yellow")
        else:
            rows_match = _ROWS_RE.search(line)
            if rows_match and row_max:
                rows = int(rows_match.group(1))
                text.append("  ")
                text.append(f"rows={rows} ", style="yellow")
                text.append(_bar(rows / row_max, ascii=use_ascii), style="yellow")
        return text

    @staticmethod
    def _append_coloured(text: Text, body: str) -> None:
        pattern = re.compile(
            r"(Seq Scan|Index Only Scan|Index Scan|Bitmap Heap Scan|Bitmap Index Scan|"
            r"Hash Join|Nested Loop|Merge Join|Hash Aggregate|GroupAggregate|"
            r"Sort|Aggregate|Filter|Limit|Unique|Materialize|Gather|"
            r"Zero rows|Single-row index lookup|Full scan on NULL key|"
            r"Covering index|Index lookup|SCAN|SEARCH|USE TEMP B-TREE)",
            re.IGNORECASE,
        )
        position = 0
        for match in pattern.finditer(body):
            if match.start() > position:
                text.append(body[position : match.start()])
            word = match.group(0)
            lowered = word.lower()
            if "seq scan" in lowered or "full scan" in lowered or lowered == "scan":
                style = "bold red"
            elif "index only" in lowered or "covering" in lowered or lowered == "search":
                style = "bold green"
            elif "index" in lowered:
                style = "bold yellow"
            elif "zero rows" in lowered or "single-row" in lowered:
                style = "bold green"
            else:
                style = "bold cyan"
            text.append(word, style=style)
            position = match.end()
        if position < len(body):
            text.append(body[position:])

    def _display_mysql_tabular(
        self,
        data: List[Dict[str, Any]],
        title: Optional[str],
        use_ascii: bool,
    ) -> None:
        preferred = [
            "id",
            "select_type",
            "table",
            "partitions",
            "type",
            "key",
            "rows",
            "filtered",
            "Extra",
        ]
        headers = [header for header in preferred if header in data[0]]
        headers += [header for header in data[0] if header not in headers]
        rows = [float(row["rows"]) for row in data if isinstance(row.get("rows"), (int, float))]
        row_max = max(rows) if rows else None

        self._print_title(title, len(data), len(headers))
        table = Table(
            show_header=True,
            header_style="bold magenta",
            box=box.ASCII if use_ascii else self.box_style,
            pad_edge=False,
        )
        caps = {"Extra": 36, "possible_keys": 18, "ref": 14, "key_len": 8}
        desired = []
        for header in headers:
            natural = cell_len(str(header))
            for row in data:
                natural = max(
                    natural,
                    min(cell_len(_plain(row.get(header))), caps.get(header, _MAX_CELL_WIDTH)),
                )
            desired.append(min(natural, caps.get(header, _MAX_CELL_WIDTH)))
        widths = _allocate_widths(desired, max(20, self._console_width - (len(headers) * 3 + 1)))
        numeric = {"id", "rows", "filtered", "key_len"}
        for header, width in zip(headers, widths):
            table.add_column(
                header,
                width=width,
                no_wrap=True,
                overflow="ellipsis",
                style="dim",
                justify="right" if header in numeric else "left",
            )

        for row in data:
            cells = []
            for header in headers:
                value = row.get(header)
                text = _styled(value)
                if header == "type" and isinstance(value, str):
                    text.stylize(self._access_style(value))
                elif header == "key" and value:
                    text.stylize("green")
                elif header == "rows" and isinstance(value, (int, float)) and row_max:
                    text = Text.assemble(
                        text,
                        " ",
                        Text(_bar(float(value) / row_max, ascii=use_ascii), style="yellow"),
                    )
                elif header == "Extra" and value:
                    text.stylize("magenta")
                cells.append(text)
            table.add_row(*cells)
        self.console.print(table)

    @staticmethod
    def _access_style(access_type: str) -> str:
        lowered = access_type.lower()
        if lowered == "all":
            return "bold red"
        if lowered in ("index", "range", "ref", "ref_or_null", "index_merge"):
            return "bold yellow"
        if lowered in ("eq_ref", "const", "system"):
            return "bold green"
        return ""

    def _display_sqlite_opcodes(
        self,
        data: List[Dict[str, Any]],
        title: Optional[str],
        use_ascii: bool,
    ) -> None:
        headers = list(data[0].keys())
        self._print_title(title, len(data), len(headers))
        table = Table(
            show_header=True,
            header_style="bold magenta",
            box=box.ASCII if use_ascii else self.box_style,
            pad_edge=False,
        )
        for header in headers:
            table.add_column(header, no_wrap=True, overflow="ellipsis", style="dim")
        for row in data:
            cells = []
            for header in headers:
                value = row.get(header)
                text = _styled(value)
                if header == "opcode" and isinstance(value, str):
                    text.stylize("bold cyan")
                cells.append(text)
            table.add_row(*cells)
        self.console.print(table)

    def _display_sqlite_query_plan(
        self,
        data: List[Dict[str, Any]],
        title: Optional[str],
        use_ascii: bool,
    ) -> None:
        self._print_title(title, len(data), 1)
        root = Tree(Text("plan", style="bold"))
        nodes: Dict[Any, Tree] = {}
        for row in data:
            node_id = row.get("id")
            parent_id = row.get("parent")
            detail = str(row.get("detail") or "")
            label = Text()
            self._append_coloured(label, detail)
            parent = nodes.get(parent_id, root)
            nodes[node_id] = parent.add(label)
        self.console.print(root)

    # ------------------------------------------------------------------
    # Partitions
    # ------------------------------------------------------------------

    #: How many subpartition rows one parent shows before the rest are
    #: summarized; a hash with 64 subpartitions would otherwise bury every
    #: other partition.
    _MAX_CHILD_ROWS = 10

    def display_partitions(
        self,
        data: List[Dict[str, Any]],
        title: Optional[str] = None,
        use_ascii: bool = False,
    ) -> None:
        """A partition view: share bars, the current partition, skew.

        A time-range listing is read as a timeline -- past, current,
        future -- with the current partition marked and a warning when no
        future one is prepared.  A hash/key listing is read as a balance --
        each partition against the mean, with the skew named when it is
        large.  Subpartitions stay under their parent, with their own share
        of it.

        The record shapes differ by backend (MySQL reports
        ``data_length``, PostgreSQL ``size_bytes``, a maintenance report
        neither), so the analysis reads what is present rather than
        demanding one shape.
        """
        view = build_partition_view(data)
        if not view.nodes:
            self.display_no_data()
            return

        self._print_partition_header(view, title)
        if view.method in ("RANGE", "LIST", "EXPRESSION"):
            self._render_range_partitions(view, use_ascii)
        else:
            self._render_hash_partitions(view, use_ascii)
        self._print_partition_legend(view)

    def _print_partition_legend(self, view: PartitionView) -> None:
        """Say what the markers and the ratio mean, once, under the table."""
        legend: List[str] = []
        if view.current:
            legend.append("\u25b6 current")
        if view.future:
            legend.append("\u2192 future")
        if any(node.is_max_bound for node in view.nodes):
            legend.append("\u221e MAXVALUE")
        if legend:
            self.console.print("[dim]" + "   ".join(legend) + "[/dim]")
        if view.skew is not None:
            self.console.print(
                "[dim]share = rows / total;  vs mean = rows / mean across all partitions[/dim]"
            )

    # ------------------------------------------------------------------
    # Partition helpers
    # ------------------------------------------------------------------

    def _print_partition_header(self, view: PartitionView, title: Optional[str]) -> None:
        self.console.print(f"\n[bold cyan]{title or 'Partitions'}[/bold cyan]")

        facts: List[str] = []
        if view.method:
            method = view.method
            if view.expression:
                method += f"({view.expression})"
            facts.append(method)
        facts.append(f"{view.partition_count} partition{'s' if view.partition_count != 1 else ''}")
        if view.has_children:
            facts.append(f"{view.leaf_count} catalogue rows")
        if view.total_rows:
            facts.append(f"{view.total_rows} rows")
        if view.total_size:
            facts.append(_human_size(view.total_size))
        self.console.print("[dim]" + " \u00b7 ".join(facts) + "[/dim]")

        if view.missing_future:
            self.console.print(
                "[yellow]\u26a0 no future partition is prepared -- "
                "the next period has nowhere to go[/yellow]"
            )
        if view.skew is not None:
            if view.skew >= 1.5:
                style, word = "red", "skew"
            elif view.skew >= 1.2:
                style, word = "yellow", "skew"
            else:
                style, word = "green", "balance"
            self.console.print(
                f"[{style}]{word} \u00d7{view.skew:.2f} -- "
                f"{view.skew_partition} is the largest partition[/{style}]"
            )
        self.console.print()

    @staticmethod
    def _share_style(fraction: float) -> str:
        if fraction >= 0.5:
            return "green"
        if fraction >= 0.2:
            return "yellow"
        if fraction > 0:
            return "cyan"
        return "dim"

    @staticmethod
    def _skew_style(ratio: float) -> str:
        if ratio >= 1.5:
            return "red"
        if ratio >= 1.2:
            return "yellow"
        return "green"

    def _share_cell(self, fraction: float, use_ascii: bool, width: int = 10) -> Text:
        style = self._share_style(fraction)
        return Text.assemble(
            Text(_bar(fraction, width=width, ascii=use_ascii), style=style),
            f" {fraction * 100:5.1f}%",
        )

    def _render_range_partitions(self, view: PartitionView, use_ascii: bool) -> None:
        total_rows = view.total_rows or 1
        total_size = view.total_size or 1
        # InnoDB gives every partition at least one extent, so empty ones
        # all report 16 KiB.  A share bar over equal numbers is noise; the
        # size is still printed, only the bar is dropped.
        sizes = [node.size for node in view.nodes if node.size is not None]
        size_varies = len(set(sizes)) > 1
        table = Table(
            show_header=True,
            header_style="bold magenta",
            box=box.ASCII if use_ascii else self.box_style,
            pad_edge=False,
        )
        table.add_column("", width=1)
        table.add_column("partition", no_wrap=True, max_width=36)
        table.add_column("bound", no_wrap=True, max_width=28, style="dim")
        table.add_column("rows", justify="right")
        table.add_column("rows %", no_wrap=True)
        table.add_column("size", justify="right")
        table.add_column("size %", no_wrap=True)

        for node in view.nodes:
            if node.name == view.current:
                marker, style = "\u25b6", "bold green"
            elif node.is_max_bound:
                marker, style = "\u221e", "magenta"
            elif node.name in view.future:
                marker, style = "\u2192", "cyan"
            else:
                marker, style = " ", ""
            rows = node.display_rows
            size = node.size
            row_share = (rows or 0) / total_rows if rows is not None else 0.0
            size_share = (size or 0) / total_size if size is not None else 0.0
            table.add_row(
                Text(marker, style=style),
                Text(node.name, style=style),
                Text(node.boundary or "\u2014"),
                Text(str(rows) if rows is not None else "\u2014"),
                self._share_cell(row_share, use_ascii),
                Text(_human_size(size)),
                (
                    self._share_cell(size_share, use_ascii)
                    if size_varies
                    else Text("\u2014", style="dim")
                ),
            )
            self._add_child_rows(table, node, use_ascii, with_bound=True, sort_by_rows=False)

        self.console.print(table)

    def _render_hash_partitions(self, view: PartitionView, use_ascii: bool) -> None:
        counts = [node.display_rows or 0 for node in view.nodes]
        total_rows = view.total_rows or 1
        mean = sum(counts) / len(counts) if counts else 0.0

        table = Table(
            show_header=True,
            header_style="bold magenta",
            box=box.ASCII if use_ascii else self.box_style,
            pad_edge=False,
        )
        table.add_column("partition", no_wrap=True, max_width=36)
        table.add_column("rows", justify="right")
        table.add_column("share", no_wrap=True)
        table.add_column("vs mean", justify="right")
        table.add_column("size", justify="right")

        for node in view.nodes:
            rows = node.display_rows or 0
            ratio = rows / mean if mean else 0.0
            share = rows / total_rows
            name_style = self._skew_style(ratio) if rows and ratio >= 1.2 else ""
            table.add_row(
                Text(node.name, style=name_style),
                Text(str(rows)),
                self._share_cell(share, use_ascii),
                Text(f"{ratio:.2f}\u00d7", style=self._skew_style(ratio) if rows else "dim"),
                Text(_human_size(node.size)),
            )
            self._add_child_rows(table, node, use_ascii, with_bound=False, sort_by_rows=True)

        self.console.print(table)

    def _add_child_rows(
        self,
        table: Table,
        node: PartitionNode,
        use_ascii: bool,
        with_bound: bool,
        sort_by_rows: bool,
    ) -> None:
        """Add a parent's subpartitions, indented and shared against it.

        The parent is the denominator, not the table: a subpartition's
        question is "how much of its partition", which is what makes a
        lopsided hash inside one range visible even when the table as a
        whole looks balanced.  ``with_bound`` says whether the table is the
        timeline layout (marker and bound columns) or the balance layout;
        ``sort_by_rows`` puts the busy subpartition first in the balance
        layout but keeps catalogue order in the timeline.
        """
        children = list(node.children)
        if not children:
            return
        parent_rows = sum(child.display_rows or 0 for child in children) or 1
        parent_size = sum(child.size or 0 for child in children) or 1
        child_mean = sum(child.display_rows or 0 for child in children) / len(children)
        child_sizes = [child.size for child in children if child.size is not None]
        child_size_varies = len(set(child_sizes)) > 1

        ordered = (
            sorted(children, key=lambda child: child.display_rows or 0, reverse=True)
            if sort_by_rows
            else children
        )
        shown = ordered[: self._MAX_CHILD_ROWS]
        hidden = ordered[self._MAX_CHILD_ROWS :]

        for index, child in enumerate(shown):
            last = index == len(shown) - 1 and not hidden
            branch = "\u2514\u2500" if last else "\u251c\u2500"
            rows = child.display_rows or 0
            ratio = rows / child_mean if child_mean else 0.0
            label = Text(f"  {branch} {child.name}", style="dim")
            count = Text(str(rows) if child.display_rows is not None else "\u2014")
            share = self._share_cell(rows / parent_rows, use_ascii, width=8)
            size_share = (
                self._share_cell((child.size or 0) / parent_size, use_ascii, width=8)
                if child_size_varies
                else Text("\u2014", style="dim")
            )
            ratio_text = Text(
                f"{ratio:.2f}\u00d7", style=self._skew_style(ratio) if rows else "dim"
            )
            size = Text(_human_size(child.size))
            if with_bound:
                table.add_row(Text(""), label, Text(""), count, share, size, size_share)
            else:
                table.add_row(label, count, share, ratio_text, size)

        if hidden:
            hidden_rows = sum(child.display_rows or 0 for child in hidden)
            hidden_size = sum(child.size or 0 for child in hidden)
            label = Text(f"  \u2026 {len(hidden)} more", style="dim")
            if with_bound:
                table.add_row(
                    Text(""),
                    label,
                    Text(""),
                    Text(str(hidden_rows)),
                    self._share_cell(hidden_rows / parent_rows, use_ascii, width=8),
                    Text(_human_size(hidden_size)),
                    (
                        self._share_cell(hidden_size / parent_size, use_ascii)
                        if child_size_varies
                        else Text("\u2014", style="dim")
                    ),
                )
            else:
                table.add_row(
                    label,
                    Text(str(hidden_rows)),
                    self._share_cell(hidden_rows / parent_rows, use_ascii, width=8),
                    Text(""),
                    Text(_human_size(hidden_size)),
                )
