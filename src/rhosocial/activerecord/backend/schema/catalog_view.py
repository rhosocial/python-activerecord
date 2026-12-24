# src/rhosocial/activerecord/backend/schema/catalog_view.py
"""A compact, lossy projection of a schema snapshot for prompt grounding.

A :class:`~.snapshot.SchemaSnapshot` is a faithful capture: every column flag,
every index attribute, sizes, row estimates, timestamps. Feeding that to a
model as context spends the budget on facts a query planner does not need. This
module projects it down to the shape a natural-language / Text2SQL front end
actually reasons over -- names, declared types, nullability, keys, and comments
-- in a deterministic order and with a deterministic text form.

The projection is **pure**: it reads a snapshot value, performs no I/O, opens no
connection, and renders no SQL. The same snapshot always yields an equal
projection, regardless of the insertion order of the source mappings or the run.

Deterministic ordering
----------------------
Tables and views are sorted by name; columns by ``(ordinal_position, name)``,
which keeps the declared order when the catalogue supplied positions and still
breaks ties deterministically when it did not; indexes by name; foreign keys by
``(columns, referred_table, referred_columns)``. Index *key column order* is
semantic and is preserved, never sorted. The rendered text uses one separator
set throughout: newline between records, ``" | "`` inside a column line,
``", "`` inside a key column list.

What the projection drops
-------------------------
Everything below is absent from every projection, and nothing silently survives
in ``extra``:

* **Snapshot envelope**: ``dialect_class``, ``captured_at``, ``database_info``,
  and the snapshot's own ``extra``.
* **Table-level**: ``schema`` (the view carries one ``schema_name``),
  ``row_count``, ``size_bytes``, ``data_size_bytes``, ``index_size_bytes``,
  ``auto_increment``, ``create_time``, ``update_time``, and ``extra``.
* **Column-level**: ``data_type_full``, ``parsed_data_type`` (the projection
  keeps the catalogue's own ``data_type`` spelling and does not normalise it --
  normalising is dialect work and this layer has no dialect), ``default_value``,
  ``is_unique``, ``is_auto_increment``, ``is_generated``, ``generated_expression``,
  ``character_maximum_length``, ``numeric_precision``, ``numeric_scale``,
  ``datetime_precision``, ``charset``, ``collation``, ``ordinal_position``
  (used for ordering only), and ``extra``.
* **Index-level**: ``index_type``, ``filter_condition`` (partial-index
  predicate), ``comment``, ``size_bytes``, ``is_visible`` (invisible/hidden
  indexes survive as ordinary indexes), ``extra``; per index column,
  ``ordinal_position``, ``is_descending``, ``is_nulls_first``,
  ``prefix_length``, ``expression`` and ``is_included``. Only plain key column
  names are kept: an index whose key is an expression, or which has no plain key
  column at all, is omitted entirely rather than projected as a keyless index.
* **Foreign-key-level**: the constraint name, ``referenced_schema``,
  ``on_update``/``on_delete`` actions, ``deferrable``/``deferred``, and
  ``extra``.
* **Never present in the snapshot type**: triggers, partition schemes and
  bounds, sequences, column profiles and value frequencies, join coverage, and
  any planner or query cost. They belong to their own introspection calls.
* **View-level**: ``definition``, ``is_updatable``, ``is_insertable``,
  ``check_option`` and the view's own columns beyond the ordinary
  ``IntrospectionColumnInfo`` projection.

A caller that needs one of those facts must read the snapshot (or the
introspector) directly; the projection cannot recover what it did not keep.

Prompt budget
-------------
:attr:`CatalogView.PROMPT_TEXT_MAX_CHARS` (4096) is the documented size an
ordinary projection is expected to fit within. The contract test's fixture --
eight tables (a tenant directory plus seven tenant-owned tables), six columns,
two indexes and a foreign key each, with a comment on every relation -- measures
3380 bytes, so a schema of that shape fits with room for ordinary variation.
``to_prompt_text`` does **not** truncate: silently dropping the tail of a
schema would make the text a different fact than the view it claims to render,
so a larger schema is the caller's selection problem (project fewer tables, or
omit comments).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, Dict, List, Optional, Tuple

from ..introspection.types import (
    ColumnNullable,
    IntrospectionTableInfo,
    TableType,
)

if TYPE_CHECKING:  # pragma: no cover
    from .snapshot import SchemaSnapshot


@dataclass(frozen=True)
class CatalogColumn:
    """One column as prompt context needs it.

    ``nullable`` is three-state on purpose: ``True`` (nullable), ``False``
    (``NOT NULL``), and ``None`` for a catalogue that answered ``UNKNOWN``.
    Collapsing the third state into ``True`` would report a promise the
    database never made.

    ``data_type`` is the catalogue's own declaration spelling (``VARCHAR(255)``,
    ``TIMESTAMP WITH TIME ZONE``); it is not parsed, normalised or mapped to a
    backend type, because doing so needs a dialect and this projection has none.
    """

    name: str
    data_type: str
    nullable: Optional[bool]
    primary_key: bool = False
    comment: Optional[str] = None


@dataclass(frozen=True)
class CatalogIndex:
    """One index, as a name, its flags, and its plain key column names.

    ``columns`` preserves the key's declared order (it is the index's shape,
    not a list to sort). An expression key or an INCLUDE-only column has no
    column name and is not represented here; see the module's drop list.
    """

    name: str
    unique: bool
    primary: bool
    columns: Tuple[str, ...]


@dataclass(frozen=True)
class CatalogForeignKey:
    """One foreign key edge, as the two column lists that join the tables."""

    columns: Tuple[str, ...]
    referred_table: str
    referred_columns: Tuple[str, ...]


@dataclass(frozen=True)
class CatalogTable:
    """One table (or view) as prompt context needs it.

    ``kind`` is the introspection ``TableType`` value (``"BASE_TABLE"``,
    ``"VIEW"``, ``"PARTITIONED_TABLE"``, ...), verbatim, so a reader can still
    tell a partitioned table, a foreign table or a materialized view from an
    ordinary one.
    """

    name: str
    kind: str
    columns: Tuple[CatalogColumn, ...]
    indexes: Tuple[CatalogIndex, ...]
    foreign_keys: Tuple[CatalogForeignKey, ...]
    comment: Optional[str] = None


@dataclass(frozen=True)
class CatalogView:
    """The whole projection: one schema name, its tables, and its views.

    Tables and views are separate sequences because a caller grounding a query
    treats them differently (a view is a query, not a store), even though both
    are projected as :class:`CatalogTable`. Membership follows the snapshot's
    ``TableType``: ``VIEW`` and ``MATERIALIZED_VIEW`` are views, everything else
    is a table; the ``kind`` field keeps the original distinction.

    Attributes:
        schema_name: The schema the snapshot was scoped to, or ``None`` when it
            was not scoped.
        tables: Base/partitioned/foreign/... tables, sorted by name.
        views: Views and materialized views, sorted by name.
    """

    #: The documented size an ordinary projection is expected to fit within,
    #: in characters (ASCII catalogue text measures the same in bytes).
    PROMPT_TEXT_MAX_CHARS: ClassVar[int] = 4096

    schema_name: Optional[str]
    tables: Tuple[CatalogTable, ...]
    views: Tuple[CatalogTable, ...]

    @classmethod
    def from_snapshot(cls, snapshot: "SchemaSnapshot") -> "CatalogView":
        """Project *snapshot* down to the catalog shape.

        Pure and deterministic: the snapshot's mapping order does not matter,
        and no value is fetched from a database. Facts the projection does not
        keep are listed in the module docstring; nothing is fetched to fill a
        gap.
        """
        tables: List[CatalogTable] = []
        views: List[CatalogTable] = []
        for relation in snapshot.tables.values():
            projected = cls._project_table(relation)
            if relation.table_type in (TableType.VIEW, TableType.MATERIALIZED_VIEW):
                views.append(projected)
            else:
                tables.append(projected)
        tables.sort(key=lambda item: item.name)
        views.sort(key=lambda item: item.name)
        return cls(
            schema_name=snapshot.schema_name,
            tables=tuple(tables),
            views=tuple(views),
        )

    def to_dict(self) -> Dict[str, Any]:
        """Serialize the projection to a plain JSON-safe dict.

        Only the projected fields appear -- the drop list is enforced by this
        method, not by hope -- and every sequence is emitted in the view's own
        order, so two equal views produce equal dicts.

        Roundtrip::

            assert CatalogView.from_dict(view.to_dict()) == view
        """
        return {
            "schema_name": self.schema_name,
            "tables": [self._table_to_dict(table) for table in self.tables],
            "views": [self._table_to_dict(view) for view in self.views],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CatalogView":
        """Rebuild a projection from ``to_dict()`` output.

        The reader trusts the shape it produced and not more: lists become
        tuples, ``nullable`` stays three-state, and no default is invented for
        a missing field.
        """
        return cls(
            schema_name=data["schema_name"],
            tables=tuple(cls._table_from_dict(item) for item in data["tables"]),
            views=tuple(cls._table_from_dict(item) for item in data["views"]),
        )

    def to_prompt_text(self) -> str:
        """Render the projection as a compact, deterministic text block.

        The form is one record per line, two spaces of indentation for a
        relation's members, and one separator set (``" | "`` within a column
        record, ``", "`` within a key column list). Comments are quoted and
        escaped onto the record's own line, so an embedded newline or quote
        cannot forge structure. The text ends without a trailing newline.

        The rendering is lossy in exactly the way the view is: it cannot show a
        fact the projection dropped. It renders no SQL and never consults a
        dialect.
        """
        header = "catalog schema={schema} tables={tables} views={views}".format(
            schema=self._text(self.schema_name) if self.schema_name else "-",
            tables=len(self.tables),
            views=len(self.views),
        )
        lines: List[str] = [header]
        for relation in self.tables:
            lines.extend(self._relation_lines("table", relation))
        for relation in self.views:
            lines.extend(self._relation_lines("view", relation))
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Projection
    # ------------------------------------------------------------------

    @classmethod
    def _project_table(cls, table: IntrospectionTableInfo) -> CatalogTable:
        """Project one ``IntrospectionTableInfo`` (its own members)."""
        columns = sorted(table.columns, key=lambda column: (column.ordinal_position, column.name))
        indexes = []
        for index in table.indexes:
            # Only plain key columns are kept: an expression key has no column
            # name to ground a query against, and an INCLUDE column is stored
            # rather than searched.
            keys = tuple(
                entry.name
                for entry in index.columns
                if not entry.is_included and entry.expression is None
            )
            if not keys:
                continue
            indexes.append(
                CatalogIndex(
                    name=index.name,
                    unique=index.is_unique,
                    primary=index.is_primary,
                    columns=keys,
                )
            )
        indexes.sort(key=lambda item: item.name)
        foreign_keys = [
            CatalogForeignKey(
                columns=tuple(foreign_key.columns),
                referred_table=foreign_key.referenced_table,
                referred_columns=tuple(foreign_key.referenced_columns),
            )
            for foreign_key in table.foreign_keys
        ]
        foreign_keys.sort(
            key=lambda item: (item.columns, item.referred_table, item.referred_columns)
        )
        return CatalogTable(
            name=table.name,
            kind=table.table_type.value,
            columns=tuple(
                CatalogColumn(
                    name=column.name,
                    data_type=column.data_type,
                    nullable=cls._nullable_flag(column.nullable),
                    primary_key=column.is_primary_key,
                    comment=column.comment,
                )
                for column in columns
            ),
            indexes=tuple(indexes),
            foreign_keys=tuple(foreign_keys),
            comment=table.comment,
        )

    @staticmethod
    def _nullable_flag(nullable: ColumnNullable) -> Optional[bool]:
        """``True``/``False``/``None`` from the three-state catalogue answer."""
        if nullable is ColumnNullable.NULLABLE:
            return True
        if nullable is ColumnNullable.NOT_NULL:
            return False
        return None

    # ------------------------------------------------------------------
    # Dict form
    # ------------------------------------------------------------------

    @staticmethod
    def _table_to_dict(table: CatalogTable) -> Dict[str, Any]:
        """One relation, as the dict form of its projected fields."""
        return {
            "name": table.name,
            "kind": table.kind,
            "comment": table.comment,
            "columns": [
                {
                    "name": column.name,
                    "data_type": column.data_type,
                    "nullable": column.nullable,
                    "primary_key": column.primary_key,
                    "comment": column.comment,
                }
                for column in table.columns
            ],
            "indexes": [
                {
                    "name": index.name,
                    "unique": index.unique,
                    "primary": index.primary,
                    "columns": list(index.columns),
                }
                for index in table.indexes
            ],
            "foreign_keys": [
                {
                    "columns": list(foreign_key.columns),
                    "referred_table": foreign_key.referred_table,
                    "referred_columns": list(foreign_key.referred_columns),
                }
                for foreign_key in table.foreign_keys
            ],
        }

    @classmethod
    def _table_from_dict(cls, data: Dict[str, Any]) -> CatalogTable:
        """One relation, rebuilt from its dict form."""
        return CatalogTable(
            name=data["name"],
            kind=data["kind"],
            comment=data["comment"],
            columns=tuple(
                CatalogColumn(
                    name=column["name"],
                    data_type=column["data_type"],
                    nullable=column["nullable"],
                    primary_key=column["primary_key"],
                    comment=column["comment"],
                )
                for column in data["columns"]
            ),
            indexes=tuple(
                CatalogIndex(
                    name=index["name"],
                    unique=index["unique"],
                    primary=index["primary"],
                    columns=tuple(index["columns"]),
                )
                for index in data["indexes"]
            ),
            foreign_keys=tuple(
                CatalogForeignKey(
                    columns=tuple(foreign_key["columns"]),
                    referred_table=foreign_key["referred_table"],
                    referred_columns=tuple(foreign_key["referred_columns"]),
                )
                for foreign_key in data["foreign_keys"]
            ),
        )

    # ------------------------------------------------------------------
    # Prompt text
    # ------------------------------------------------------------------

    def _relation_lines(self, label: str, relation: CatalogTable) -> List[str]:
        """The lines one relation contributes to the prompt text."""
        head = "{label} {name} [{kind}]".format(label=label, name=relation.name, kind=relation.kind)
        if relation.comment:
            head += " comment=" + self._quoted(relation.comment)
        lines = [head]
        for column in relation.columns:
            parts = [column.name, column.data_type, self._nullability(column.nullable)]
            if column.primary_key:
                parts.append("PK")
            if column.comment:
                parts.append("comment=" + self._quoted(column.comment))
            lines.append("  " + " | ".join(parts))
        for index in relation.indexes:
            flags = []
            if index.unique:
                flags.append("[UNIQUE]")
            if index.primary:
                flags.append("[PRIMARY]")
            lines.append(
                "  index {name}{flags} ({keys})".format(
                    name=index.name,
                    flags=(" " + " ".join(flags) if flags else ""),
                    keys=", ".join(index.columns),
                )
            )
        for foreign_key in relation.foreign_keys:
            lines.append(
                "  fk ({columns}) -> {table} ({referred})".format(
                    columns=", ".join(foreign_key.columns),
                    table=foreign_key.referred_table,
                    referred=", ".join(foreign_key.referred_columns),
                )
            )
        return lines

    @staticmethod
    def _nullability(nullable: Optional[bool]) -> str:
        """The word a column line writes for its nullability."""
        if nullable is None:
            return "UNKNOWN"
        return "NULL" if nullable else "NOT NULL"

    @staticmethod
    def _text(value: str) -> str:
        """A bare catalogue string, with whitespace folded to one space."""
        return " ".join(value.split())

    @staticmethod
    def _quoted(value: str) -> str:
        """A comment as one escaped, double-quoted token.

        The escape set is what an embedded quote, backslash, newline or tab
        needs to stay on one line: the newline and tab become their two-character
        spellings rather than whitespace, and a run of spaces becomes one space.
        Without this a comment could write a second record that the reader
        would take as schema structure.
        """
        escaped = (
            value.replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\r\n", "\\n")
            .replace("\n", "\\n")
            .replace("\r", "\\n")
            .replace("\t", "\\t")
        )
        return '"' + " ".join(escaped.split()) + '"'


__all__ = [
    "CatalogColumn",
    "CatalogForeignKey",
    "CatalogIndex",
    "CatalogTable",
    "CatalogView",
]
