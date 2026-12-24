# src/rhosocial/activerecord/backend/expression_registry/query_kinds.py
"""The read-only query kind preset: which artifacts an untrusted channel may name.

A codec read is the moment an artifact written elsewhere becomes a live node in
this process. :class:`~.serialization.ExpressionSerializer` refuses an unknown
kind, a leftover envelope field, and an unrecognised parameter -- but it does
not decide *which kinds* a given channel admits. Its default table is the whole
registry, DML and DDL included, because writing artifacts have to round-trip
too, and it stays that way on purpose: a reader belongs to its caller.

This module publishes the other half of that decision. :data:`QUERY_KINDS` is a
frozen preset of the DQL kinds a natural-language / Text2SQL style front end
may accept from untrusted input; the preset is a value, so the same frozen set
can be handed to :class:`ExpressionSerializer` and to a narrowed registry
without either side re-stating it.

The contract the preset states:

* **Untrusted input.** It is a *read* allowlist. A kind in it is one this
  channel can rebuild from an artifact; a kind outside it -- DML, DDL, a
  transaction, ``EXPLAIN``, or a raw-SQL node -- is refused by name with the
  codec's own error. Nothing here restricts what a trusted writer may produce.
* **No dialect.** An artifact carries no dialect, and the preset has no dialect
  parameter. A tree decoded under the preset is unbound; render it with
  :class:`~..expression.bases.bases.RenderDialect` (or bind each node) exactly
  as any other artifact.
* **No DML, no DDL.** The preset names the nodes a query needs -- the query
  statements, their sources, predicates, functions, clauses, and the data-type
  values a ``CAST`` carries -- and nothing whose rendering moves or defines
  data.

Derivation rule
---------------
The preset is **derived from the registry, not transcribed from class names**.
A registered kind is admitted when the class it resolves to

1. opts into the default table (``REGISTER_BY_DEFAULT``) -- a node whose
   rendered SQL is caller-vouched text marks itself out beside its own class,
   and a read-only channel must not let an artifact choose that SQL;
2. lives in one of the expression package's read-only families
   (:attr:`QueryExpressionKinds.FAMILIES`) -- a family is a module: clauses
   (``query_parts``), sources, functions, predicates, operators, data types,
   column nodes, value nodes, relation sources, the DQL statements, the
   aggregate ``FILTER`` clause and the full-text ``MATCH`` predicate;
3. is not one of the explicitly refused non-query shapes
   (:attr:`QueryExpressionKinds.EXCLUDED_KINDS`) -- today ``for_update_clause``,
   which asks the server to take write locks on the selected rows.

Everything else stays out because it falls outside those families: the DML,
DDL, transaction and ``EXPLAIN`` statement modules, the property-graph module
(it mixes graph DDL statements and read clauses in one module, so a module-level
rule cannot separate them), the framework's own catalogue queries, the DDL
object descriptors, and the raw-SQL nodes. The consequence for maintenance is
the point of deriving it: a new read-only node added to an admitted family is in
the preset automatically, and a new family is one tuple entry.

What the preset deliberately does not promise:

* a backend's own expression kinds. The families are core's module paths, so a
  dialect-only function node is outside the preset; a channel that needs one
  merges that backend's table and narrows it itself, applying the same three
  conditions (:meth:`QueryExpressionKinds.derive` accepts a registry for
  exactly that question);
* rendering support. Admitting a kind says the reader can rebuild it, not that
  every dialect implements its formatter -- a dialect that cannot render it
  refuses at ``to_sql()``, naming the missing formatter;
* that a query is cheap or harmless. ``SELECT`` may still scan a billion rows,
  and the caller owns that policy.
"""

from dataclasses import dataclass
from typing import ClassVar, Iterator, Optional, Tuple

from .core_registry import CORE_EXPRESSION_REGISTRY
from .registry import ExpressionRegistry
from .serialization import ExpressionSerializer

_CORE_EXPRESSION = "rhosocial.activerecord.backend.expression"


@dataclass(frozen=True)
class QueryExpressionKinds:
    """A frozen allowlist of the read-only kinds an untrusted channel may name.

    The value is produced by :meth:`derive`; the module publishes one instance
    as :data:`QUERY_KINDS`. Holding it as a value is what lets a server hand the
    *same* set to the serializer, to a narrowed registry and to its own policy
    checks, instead of three places each narrowing a copy.

    Attributes:
        kinds: Every admitted kind, sorted. It is a tuple rather than a set so
            that ordering is part of the value (:class:`ExpressionSerializer`
            takes a sequence of patterns, and a stable order makes a logged
            preset diffable).

    Example:
        >>> from rhosocial.activerecord.backend.expression_registry import (
        ...     QUERY_KINDS, ExpressionSerializer,
        ... )
        >>> reader = ExpressionSerializer(allowed_types=QUERY_KINDS.kinds)
        >>> node = reader.deserialize(artifact)      # DQL only, or refused
    """

    kinds: Tuple[str, ...]

    #: The read-only families the preset is derived from: one
    #: ``(module, what it holds)`` pair per family. A family is a module of the
    #: core expression package that declares query shapes and no statement that
    #: writes. Adding a read-only family is one entry here; renaming a module
    #: breaks the preset's contract test, which imports every entry.
    FAMILIES: ClassVar[Tuple[Tuple[str, str], ...]] = (
        (_CORE_EXPRESSION + ".query_parts", "clauses, order items, pivots"),
        (_CORE_EXPRESSION + ".sources", "table sources, subqueries, CTEs"),
        (_CORE_EXPRESSION + ".functions", "scalar, aggregate and window functions"),
        (_CORE_EXPRESSION + ".predicates", "comparison, logical and pattern predicates"),
        (_CORE_EXPRESSION + ".operators", "arithmetic, concatenation, parentheses"),
        (_CORE_EXPRESSION + ".types", "data-type values a CAST carries"),
        (_CORE_EXPRESSION + ".column_types", "column references and annotations"),
        (_CORE_EXPRESSION + ".value_types", "parameters, identifiers, wildcards"),
        (_CORE_EXPRESSION + ".objects.relation", "table and view sources for FROM"),
        (_CORE_EXPRESSION + ".statements.dql", "the query and set-operation statements"),
        (_CORE_EXPRESSION + ".statements.filter_clause", "aggregate FILTER (WHERE ...)"),
        (_CORE_EXPRESSION + ".statements.fulltext_match", "the full-text MATCH predicate"),
    )

    #: Nodes inside an admitted family that are still not query shapes.
    #:
    #: ``for_update_clause`` is ``SELECT ... FOR UPDATE``: it selects columns like
    #: any other query, but asks the server to take write locks on the rows it
    #: reads. A channel that promises reads refuses it by name instead of
    #: inheriting it from its module.
    EXCLUDED_KINDS: ClassVar[Tuple[str, ...]] = ("for_update_clause",)

    @classmethod
    def derive(cls, registry: Optional[ExpressionRegistry] = None) -> "QueryExpressionKinds":
        """Derive the preset from a kind table by the documented rule.

        Args:
            registry: The table to derive from. Defaults to core's published
            table, which is what :data:`QUERY_KINDS` uses. A caller may pass
            its own -- to ask what *this* rule admits from another table -- but
            the families are core's module paths, so a backend's own expression
            module lies outside them all; such a kind stays out until that
            caller narrows a channel of its own. The rule is the one stated in
            the module docstring, not a fact about this instance.

        Returns:
            A frozen preset holding the admitted kinds, sorted.

        Resolution imports only classes the table already registered; no
        discovery happens here, and an unregistered kind cannot be admitted
        because it never appears in ``node_kinds()``.
        """
        source = CORE_EXPRESSION_REGISTRY if registry is None else registry
        families = tuple(module for module, _ in cls.FAMILIES)
        admitted = []
        for kind in source.node_kinds():
            if kind in cls.EXCLUDED_KINDS:
                continue
            target = source.resolve_node(kind)
            # Condition 1: a caller-vouched SQL node opts out of the default
            # table, and a read is untrusted input by construction.
            if not target.REGISTER_BY_DEFAULT:
                continue
            # Condition 2: a family is a module prefix, never a kind spelling.
            module = target.__module__
            if not any(module == family or module.startswith(family + ".") for family in families):
                continue
            admitted.append(kind)
        return cls(kinds=tuple(sorted(admitted)))

    def __contains__(self, kind: object) -> bool:
        """Whether *kind* is in the preset."""
        return kind in self.kinds

    def __iter__(self) -> Iterator[str]:
        """Iterate the admitted kinds in sorted order."""
        return iter(self.kinds)

    def __len__(self) -> int:
        """The number of admitted kinds."""
        return len(self.kinds)

    def serializer(self, max_depth: Optional[int] = None) -> ExpressionSerializer:
        """A codec configured with this preset as its kind allowlist.

        Args:
            max_depth: The reader's nesting limit; ``None`` keeps the codec's
            own default rather than restating a number that belongs to it.

        Returns:
            An :class:`ExpressionSerializer` whose ``deserialize`` admits exactly
            this preset and refuses every other kind by name.
        """
        if max_depth is None:
            return ExpressionSerializer(allowed_types=self.kinds)
        return ExpressionSerializer(max_depth=max_depth, allowed_types=self.kinds)

    def registry(self, source: Optional[ExpressionRegistry] = None) -> ExpressionRegistry:
        """A frozen registry view admitting exactly this preset.

        For callers that reach the codec through the lower layer
        (``decode_artifact``/``deserialize(registry=...)``) rather than through
        a configured serializer: the view carries the source's admitted kinds
        minus everything the preset refuses, so an artifact naming a writing
        kind fails as ``kind_not_registered`` naming that kind.

        Args:
            source: The table to narrow. Defaults to core's published table.

        Returns:
            A frozen registry; narrowing a read never touches the source.
        """
        table = CORE_EXPRESSION_REGISTRY if source is None else source
        view = table.twin()
        for kind in view.node_kinds():
            if kind not in self.kinds:
                view.unregister_node(kind)
        return view.freeze()


#: The preset an untrusted read-only channel uses: core's DQL kinds, derived.
QUERY_KINDS = QueryExpressionKinds.derive()

__all__ = ["QueryExpressionKinds", "QUERY_KINDS"]
