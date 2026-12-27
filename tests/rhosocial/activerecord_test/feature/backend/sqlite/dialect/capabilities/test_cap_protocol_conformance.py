# tests/rhosocial/activerecord_test/feature/backend/sqlite/dialect/capabilities/test_cap_protocol_conformance.py
"""
Tests to verify SQLiteDialect protocol conformance and protocol non-overlap.

This test ensures:
0. SQLiteDialect's standalone column-type mixin answers the no-extras default
1. SQLiteDialect implements all methods defined in the protocols it claims to support
2. All protocols have at least one member
3. No two protocols share the same method name (no overlap)
4. Method signatures on SQLiteDialect match Protocol declarations
5. Protocol-declared methods exist in corresponding Mixins (forward coverage)
6. Mixin-implemented methods are declared in corresponding Protocols (reverse coverage)
"""

import inspect
import sys
from itertools import combinations

if sys.version_info >= (3, 13):
    from typing import get_protocol_members
elif sys.version_info >= (3, 12):
    from typing import _get_protocol_attrs as get_protocol_members

import pytest
from rhosocial.activerecord.backend.dialect import protocols as dialect_protocols
from rhosocial.activerecord.backend.suggestion import protocols as suggestion_protocols
from rhosocial.activerecord.backend.impl.sqlite import dialect as sqlite_dialect
from rhosocial.activerecord.backend.impl.sqlite import mixins as sqlite_mixins
from rhosocial.activerecord.backend.impl.sqlite import protocols as sqlite_protocols


def test_sqlite_column_type_mixin_answers_no_extras():
    """The standalone mixin supplies the no-extras answer the removed core mixin gave."""
    d = sqlite_dialect.SQLiteDialect()
    assert d.suggest_specific_column_types().table == {}


def get_all_protocol_methods(proto: type) -> set:
    """Extract all public method names from a protocol, including inherited."""
    members = set()
    if sys.version_info >= (3, 13):
        members = get_protocol_members(proto)
    elif sys.version_info >= (3, 12):
        members = get_protocol_members(proto)
    else:
        # Walk MRO to include methods from parent protocols
        for cls in proto.__mro__:
            if cls is object:
                continue
            for name in cls.__dict__:
                if name.startswith("_"):
                    continue
                val = cls.__dict__[name]
                if callable(val) or isinstance(val, (property, classmethod, staticmethod)):
                    members.add(name)
            members.update(k for k in getattr(cls, "__annotations__", {}) if not k.startswith("_"))
    return members


def _own_annotations(cls: type) -> dict:
    """Annotations declared on cls itself, minus ones inherited from a base.

    Python 3.8/3.9's typing.Protocol copies a base protocol's annotations into
    the subclass' __annotations__; 3.10+ do not. Subtracting annotations that
    also appear on any MRO base makes member extraction version-stable.
    """
    own = dict(getattr(cls, "__annotations__", {}))
    for base in getattr(cls, "__mro__", ())[1:]:
        for key in getattr(base, "__annotations__", {}):
            own.pop(key, None)
    return own


def get_own_protocol_methods(proto: type) -> set:
    """Extract public method names declared directly on a protocol (not inherited).

    Used for forward coverage: only checks methods the protocol itself declares,
    since parent protocol methods are typically implemented by generic mixins.
    """
    members = set()
    for name in proto.__dict__:
        if name.startswith("_"):
            continue
        val = proto.__dict__[name]
        if callable(val) or isinstance(val, (property, classmethod, staticmethod)):
            members.add(name)
    members.update(k for k in _own_annotations(proto) if not k.startswith("_"))
    return members


SQLITE_PROTOCOLS = [

    # Introspection is four families and SQLite answers every one (some as "not
    # supported here", which is still an answer), so all four belong in the
    # positive list.
    dialect_protocols.DQLSupport,
    dialect_protocols.DMLSupport,
    dialect_protocols.DDLColumnSupport,
    dialect_protocols.ExpressionSupport,
    dialect_protocols.NamedArgumentSupport,
    dialect_protocols.OperatorPredicateSupport,
    dialect_protocols.DatabaseNameSupport,
    dialect_protocols.PropertyGraphNameSupport,
    dialect_protocols.SchemaNameSupport,
    dialect_protocols.LpadSupport,
    dialect_protocols.RepeatSupport,
    dialect_protocols.RpadSupport,
    dialect_protocols.TrimSupport,

    # A trigger names the routine it calls, so spelling a routine object is
    # required even by a dialect that cannot create one. Whether SQLite
    # *manages* routines is asked separately, by CreateRoutineSupport and
    # DropRoutineSupport in SQLITE_NOT_IMPLEMENTED.
    dialect_protocols.RoutineObjectSupport,
    dialect_protocols.FunctionCallSupport,
    dialect_protocols.PredicateSupport,
    dialect_protocols.DateTimeSupport,
    dialect_protocols.RelationSourceSupport,
    # ILIKE is composed because the generic mixin is a portable fallback, not a
    # refusal: with supports_ilike() False it renders LOWER(col) LIKE
    # LOWER(pattern), which SQLite executes. The statement works rather than
    # being left unrenderable, which is why this protocol is met here.
    dialect_protocols.ILIKESupport,

    sqlite_protocols.SQLiteVirtualTableSupport,


    sqlite_protocols.SQLitePragmaSupport,


    sqlite_protocols.SQLiteExtensionSupport,


    sqlite_protocols.SQLiteReindexSupport,


    sqlite_protocols.SQLiteMaintenanceSupport,


    dialect_protocols.CTESupport,


    dialect_protocols.FilterClauseSupport,


    dialect_protocols.WindowFunctionSupport,


    dialect_protocols.JSONSupport,
# UUID value expressions are declared rather than absent: SQLiteDialect
    # composes UUIDMixin, whose probes report False for every operation, so
    # generation raises UnsupportedFeatureError with a Python-side suggestion
    # instead of another backend's function.
    dialect_protocols.UUIDSupport,


    dialect_protocols.ReturningSupport,
    dialect_protocols.PartitionSelectionSupport,
    dialect_protocols.PartitionSelectionOptionsSupport,
    dialect_protocols.PartitionSelectionSelectSupport,
    dialect_protocols.PartitionSelectionInsertSupport,
    dialect_protocols.PartitionSelectionUpdateSupport,
    dialect_protocols.PartitionSelectionDeleteSupport,
    dialect_protocols.PartitionSelectionMergeSupport,
    dialect_protocols.ReturningOptionsSupport,
    dialect_protocols.ReturningInsertSupport,
    dialect_protocols.ReturningUpdateSupport,
    dialect_protocols.ReturningDeleteSupport,


    dialect_protocols.AdvancedGroupingSupport,


    dialect_protocols.ArraySupport,


    dialect_protocols.ExplainSupport,


    dialect_protocols.GraphSupport,


    dialect_protocols.LockingSupport,


    dialect_protocols.MergeSupport,


    dialect_protocols.OrderedSetAggregationSupport,


    dialect_protocols.QualifyClauseSupport,


    dialect_protocols.TemporalTableSupport,


    dialect_protocols.UpsertSupport,


    dialect_protocols.InsertOrClauseSupport,


    dialect_protocols.LateralJoinSupport,


    dialect_protocols.WildcardSupport,


    dialect_protocols.JoinSupport,


    dialect_protocols.SetOperationSupport,


    dialect_protocols.NamespaceSupport,


    dialect_protocols.TableObjectSupport,


    dialect_protocols.ViewObjectSupport,


    dialect_protocols.MaterializedViewObjectSupport,


    dialect_protocols.ForeignTableObjectSupport,


    dialect_protocols.IndexObjectSupport,


    dialect_protocols.SequenceObjectSupport,


    dialect_protocols.TriggerObjectSupport,


    dialect_protocols.TypeObjectSupport,


    dialect_protocols.SynonymObjectSupport,


    dialect_protocols.ConstraintSupport,


    dialect_protocols.TruncateSupport,


    dialect_protocols.TransactionalDDLSupport,


    dialect_protocols.CreateSchemaSupport,


    dialect_protocols.DropSchemaSupport,


    dialect_protocols.GeneratedColumnSupport,


    dialect_protocols.IntrospectionContainerSupport,
    dialect_protocols.StructureIntrospectionSupport,
    dialect_protocols.OperationalStatsIntrospectionSupport,
    dialect_protocols.DataProfileIntrospectionSupport,
    dialect_protocols.DdlExtractionIntrospectionSupport,


    dialect_protocols.TransactionControlSupport,




    dialect_protocols.AlterTableModifierSupport,


    dialect_protocols.AutoIncrementColumnSupport,


    dialect_protocols.DatabaseAssignedColumnSupport,


    dialect_protocols.IdentityColumnSupport,




    dialect_protocols.CollationSupport,


    dialect_protocols.DataTypeSupport,


    # Column classes: which operations a value carries, where DataTypeSupport
    # answers how it is stored.
    suggestion_protocols.ColumnTypeSuggestionSupport,


    dialect_protocols.PartitionSupport,
    dialect_protocols.PartitionMaintenanceSupport,
    dialect_protocols.SubpartitionMaintenanceSupport,


    dialect_protocols.ColumnAttributeSupport,


    dialect_protocols.CommentSupport,


    dialect_protocols.CreateTableSupport,


    dialect_protocols.CreateTableLikeSupport,


    dialect_protocols.CreateTableAsSupport,


    dialect_protocols.CreateTableCloneSupport,


    dialect_protocols.CreateTableUsingTemplateSupport,


    dialect_protocols.DropTableSupport,


    dialect_protocols.AlterTableSupport,


    dialect_protocols.CreateViewSupport,


    dialect_protocols.DropViewSupport,


    dialect_protocols.MaterializedViewSupport,


    dialect_protocols.CreateIndexSupport,


    dialect_protocols.DropIndexSupport,


    dialect_protocols.FulltextIndexSupport,


    dialect_protocols.CreateTriggerSupport,


    dialect_protocols.DropTriggerSupport,


    dialect_protocols.CreateTypeSupport,


    dialect_protocols.AlterTypeSupport,


    dialect_protocols.DropTypeSupport,


    dialect_protocols.CreateDomainSupport,


    dialect_protocols.AlterDomainSupport,


    dialect_protocols.DropDomainSupport,


    dialect_protocols.TimestampSupport,


    dialect_protocols.DqlOrderSupport,


]


# Generic protocols SQLiteDialect intentionally does NOT implement.
# Listing them explicitly makes the omission a deliberate, tested contract:
# if SQLite ever gains one of these by accident, the negative test fails and
# forces a conscious decision (and update of this list).
SQLITE_NOT_IMPLEMENTED = [
    dialect_protocols.CreateDatabaseSupport,
    dialect_protocols.DropDatabaseSupport,
    dialect_protocols.AlterDatabaseSupport,
    # SQLite has no sequence object -- it numbers rows with AUTOINCREMENT/ROWID
    # -- so CREATE/DROP/ALTER SEQUENCE are not statements the engine parses.
    # SQLiteDialect therefore mixes in no base providing those formatters, and
    # these three protocols name formatters that do not exist. SequenceObjectSupport
    # above is a different capability and is still met: naming a Sequence is
    # untouched, so Sequence(dialect, "s").to_sql() renders.
    dialect_protocols.CreateSequenceSupport,
    dialect_protocols.DropSequenceSupport,
    dialect_protocols.AlterSequenceSupport,
    # RoutineObjectSupport is absent here on purpose, and it used to be present.
    # It asks whether a routine *object* can be spelled, and a trigger names the
    # routine it calls -- so a dialect with triggers must be able to spell one.
    # SQLite has no CREATE FUNCTION, but that is a different question, and
    # CreateRoutineSupport / DropRoutineSupport below are where it is asked.
    dialect_protocols.GraphTableSupport,
    dialect_protocols.SQLXMLSupport,
    dialect_protocols.SQLXMLParsingSupport,
    dialect_protocols.SQLXMLSerializationSupport,
    dialect_protocols.SQLXMLConstructionSupport,
    dialect_protocols.SQLXMLAggregationSupport,
    dialect_protocols.SQLXMLQueryingSupport,
    dialect_protocols.CreateRoutineSupport,
    dialect_protocols.DropRoutineSupport,
    dialect_protocols.PivotSupport,
]



def get_all_generic_protocols() -> set:
    """Discover every generic dialect protocol defined in protocols.py.

    Used to prove that the positive list and the negative list together
    partition the full protocol space — so a newly added protocol cannot
    slip through unclassified.
    """
    from typing import Protocol

    discovered = {}
    for name, obj in inspect.getmembers(dialect_protocols, inspect.isclass):
        if Protocol not in getattr(obj, "__mro__", []) or not name.endswith("Support"):
            continue
        if name.endswith("SuggestionSupport"):
            continue  # pure-interface suggestion protocols are exempt
        assert name == obj.__name__, f"unexpected protocol alias: {name}"
        discovered[name] = obj
    return discovered


class TestSQLiteDialectProtocolConformance:
    """Assert SQLiteDialect implements all protocols it declares to support."""

    @pytest.fixture
    def dialect(self):
        """Create a SQLiteDialect instance for testing."""
        return sqlite_dialect.SQLiteDialect()

    @pytest.mark.parametrize("protocol", SQLITE_PROTOCOLS)
    def test_implements_protocol(self, dialect, protocol):
        """SQLiteDialect should implement each protocol in SQLITE_PROTOCOLS."""
        assert isinstance(dialect, protocol), (
            f"SQLiteDialect does not implement protocol {protocol.__name__}, "
            f"missing methods: {get_all_protocol_methods(protocol) - set(dir(dialect))}"
        )

    @pytest.mark.parametrize("protocol", SQLITE_NOT_IMPLEMENTED)
    def test_does_not_implement_protocol(self, dialect, protocol):
        """SQLiteDialect must NOT implement any protocol in SQLITE_NOT_IMPLEMENTED.

        This is the negative half of the contract. When a generic protocol is
        intentionally unsupported by SQLite, it is listed here so that an
        accidental future implementation is caught (isinstance() would flip to
        True and the test would fail, prompting a conscious decision).
        """
        assert not isinstance(dialect, protocol), (
            f"SQLiteDialect unexpectedly implements {protocol.__name__}. "
            f"If this is intentional, move it from SQLITE_NOT_IMPLEMENTED to "
            f"SQLITE_PROTOCOLS (and implement the behaviour fully)."
        )

    def test_positive_and_negative_lists_partition_all_protocols(self):
        """Positive and negative lists must together cover every generic protocol.

        This guards against silently-unclassified protocols: any newly added
        generic protocol must be placed into exactly one of the two lists.
        """
        all_protos = get_all_generic_protocols()
        # Each protocol lives in a submodule of the protocols package, so the
        # generic ones are identified by the package they live in rather than by
        # an exact module path.
        generic = [p for p in SQLITE_PROTOCOLS
                   if p.__module__.startswith(dialect_protocols.__name__ + ".")]
        positive = {p.__name__ for p in generic}
        negative = {p.__name__ for p in SQLITE_NOT_IMPLEMENTED}

        overlap = positive & negative
        assert not overlap, (
            f"Protocols listed in BOTH positive and negative lists: {sorted(overlap)}"
        )

        unclassified = set(all_protos) - positive - negative
        assert not unclassified, (
            f"Generic protocols not classified for SQLite: {sorted(unclassified)}. "
            f"Add each to SQLITE_PROTOCOLS or SQLITE_NOT_IMPLEMENTED."
        )

        stale = (positive | negative) - set(all_protos)
        assert not stale, (
            f"Names in lists that are not discovered generic protocols (stale?): {sorted(stale)}"
        )



#: Compatibility aggregates that deliberately declare no members of their own.
#: They inherit their vocabulary from the domain protocols, so the
#: "every protocol has a member" guard has nothing to measure on them.
AGGREGATE_PROTOCOLS = {"ReturningSupport", "PartitionSelectionSupport"}


class TestProtocolNonOverlap:
    """Assert protocols do not have overlapping method names."""

    def test_no_interface_overlap_between_protocols(self):
        """No two protocols should share the same method name."""
        # Own members only: the named-object protocols share NamespaceSupport by
        # design, and shared base members are not a collision.
        member_map = {
            proto.__name__: get_own_protocol_methods(proto)
            for proto in SQLITE_PROTOCOLS
            if proto.__name__ not in AGGREGATE_PROTOCOLS
        }

        for name, members in member_map.items():
            assert len(members) > 0, f"Protocol {name} has no members defined"

        violations = []
        for (name_a, members_a), (name_b, members_b) in combinations(member_map.items(), 2):
            overlap = members_a & members_b
            if overlap:
                violations.append(f"{name_a} ∩ {name_b} = {overlap}")

        assert not violations, (
            "The following protocols have overlapping interfaces, need to merge or rename:\n"
            + "\n".join(f"  • {v}" for v in violations)
        )


class TestSQLiteExpressionDialectSeparation:
    """Verify SQLite-specific expression classes delegate to dialect for SQL generation.

    Expression-Dialect separation means expression classes collect parameters
    and delegate to_sql() to dialect.format_*() methods, never directly
    constructing SQL strings.
    """

    EXPRESSION_DIALECT_PAIRS = [
        ("SQLiteReindexStatement", "format_reindex_statement"),
        ("SQLiteVacuumStatement", "format_vacuum_statement"),
        ("SQLiteAnalyzeStatement", "format_analyze_statement"),
        ("SQLiteAttachStatement", "format_attach_statement"),
        ("SQLiteDetachStatement", "format_detach_statement"),
    ]

    @pytest.mark.parametrize("expr_name,format_method", EXPRESSION_DIALECT_PAIRS)
    def test_expression_delegates_to_dialect(self, expr_name, format_method):
        """Expression.to_sql() should delegate to dialect.format_*() method."""
        from rhosocial.activerecord.backend.impl.sqlite import expression as sqlite_expr

        # Find the expression class
        expr_class = None
        for module_name in dir(sqlite_expr):
            module = getattr(sqlite_expr, module_name)
            if hasattr(module, expr_name):
                expr_class = getattr(module, expr_name)
                break

        if expr_class is None:
            expr_class = getattr(sqlite_expr, expr_name, None)

        assert expr_class is not None, f"Expression class {expr_name} not found"

        # Verify the dialect has the corresponding format method
        dialect = sqlite_dialect.SQLiteDialect()
        assert hasattr(dialect, format_method), (
            f"SQLiteDialect missing format method {format_method} for expression {expr_name}"
        )


# ============================================================================
# Protocol Implementation Completeness Tests
# ============================================================================

# Map from SQLite-specific Protocol to corresponding Mixin class
SQLITE_PROTOCOL_MIXIN_PAIRS = [
    (sqlite_protocols.SQLiteExtensionSupport, sqlite_mixins.SQLiteExtensionMixin),
    (sqlite_protocols.SQLitePragmaSupport, sqlite_mixins.SQLitePragmaMixin),
    (sqlite_protocols.SQLiteVirtualTableSupport, sqlite_mixins.SQLiteVirtualTableMixin),
    (sqlite_protocols.SQLiteReindexSupport, sqlite_mixins.SQLiteReindexMixin),
    (sqlite_protocols.SQLiteMaintenanceSupport, sqlite_mixins.SQLiteMaintenanceMixin),
]


class TestProtocolMethodSignatureConformance:
    """Verify SQLiteDialect method signatures match Protocol declarations.

    Python's @runtime_checkable Protocol only checks method existence,
    not signature compatibility. This test catches parameter mismatches.
    """

    # Known signature mismatches between dialect implementations and generic protocols.
    # Generic Mixins use expr-based signatures instead of named params defined in protocols.
    # These are pre-existing issues that require a broader refactoring to fix.
    _SIGNATURE_MISMATCH_EXCLUSIONS = {
        # JSONSupport: format_json_table_expression uses _expr instead of expr
        ("JSONSupport", "format_json_table_expression"),
        # AdvancedGroupingSupport: Mixin uses expr instead of named params
        ("AdvancedGroupingSupport", "format_grouping_clause"),
        # GraphSupport: Mixin uses expr instead of clause
        ("GraphSupport", "format_match_clause"),
        # OrderedSetAggregationSupport: Mixin uses expr instead of aggregation
        ("OrderedSetAggregationSupport", "format_ordered_set_aggregation"),
        # QualifyClauseSupport: Mixin uses expr instead of clause
        ("QualifyClauseSupport", "format_qualify_clause"),
        # ViewObjectSupport: Materialized view methods use expr instead of named params
        ("ViewObjectSupport", "format_create_materialized_view_statement"),
        ("ViewObjectSupport", "format_drop_materialized_view_statement"),
        ("ViewObjectSupport", "format_refresh_materialized_view_statement"),
    }

    @pytest.fixture
    def dialect(self):
        """Create a SQLiteDialect instance for testing."""
        return sqlite_dialect.SQLiteDialect()

    @pytest.mark.parametrize("protocol", SQLITE_PROTOCOLS)
    def test_method_signatures_match_protocol(self, dialect, protocol):
        """Each method on SQLiteDialect must have a compatible signature
        with the corresponding Protocol method."""
        proto_methods = get_all_protocol_methods(protocol)
        missing = []
        signature_mismatch = []

        for method_name in proto_methods:
            # Check existence
            if not hasattr(dialect, method_name):
                missing.append(method_name)
                continue

            # Check signature compatibility
            # Skip known mismatches between dialect implementations and generic protocols
            if (protocol.__name__, method_name) in self._SIGNATURE_MISMATCH_EXCLUSIONS:
                continue

            proto_method = getattr(protocol, method_name, None)
            dialect_method = getattr(dialect, method_name)

            if proto_method is not None and callable(proto_method):
                try:
                    proto_sig = inspect.signature(proto_method)
                    dialect_sig = inspect.signature(dialect_method)

                    # Compare parameter names (excluding 'self')
                    proto_params = [p for p in proto_sig.parameters.values() if p.name != "self"]
                    dialect_params = [p for p in dialect_sig.parameters.values() if p.name != "self"]

                    # Dialect must accept at least all required proto params
                    proto_required = [
                        p
                        for p in proto_params
                        if p.default is inspect.Parameter.empty
                        and p.kind
                        not in (
                            inspect.Parameter.VAR_POSITIONAL,
                            inspect.Parameter.VAR_KEYWORD,
                        )
                    ]
                    dialect_param_names = {p.name for p in dialect_params}

                    for req_param in proto_required:
                        if req_param.name not in dialect_param_names:
                            signature_mismatch.append(
                                f"{method_name}: missing required param '{req_param.name}' from protocol"
                            )
                except (ValueError, TypeError):
                    pass  # Some protocol methods can't be inspected

        assert not missing, f"SQLiteDialect missing methods for {protocol.__name__}: {missing}"
        assert not signature_mismatch, f"Signature mismatches for {protocol.__name__}: {signature_mismatch}"


class TestProtocolMixinForwardCoverage:
    """Verify every method declared in Protocol is implemented in Mixin.

    This catches the failure mode where a Protocol declares format_* or
    supports_* methods but the corresponding Mixin doesn't implement them.
    """

    @pytest.mark.parametrize("protocol,mixin", SQLITE_PROTOCOL_MIXIN_PAIRS)
    def test_protocol_declared_methods_are_implemented(self, protocol, mixin):
        """Every format_* / supports_* / get_* in Protocol must exist in Mixin.

        Only checks methods declared directly on the protocol (not inherited
        from parent protocols), since parent protocol methods are typically
        implemented by generic mixins rather than the SQLite-specific one.
        """
        proto_methods = get_own_protocol_methods(protocol)
        mixin_methods = {name for name in dir(mixin) if not name.startswith("_")}
        missing = proto_methods - mixin_methods
        assert not missing, (
            f"{mixin.__name__} does not implement these methods declared in {protocol.__name__}: {missing}"
        )


class TestProtocolMixinReverseCoverage:
    """Verify every format_*/supports_*/get_* in Mixin is declared in Protocol.

    This catches the failure mode where a Mixin implements format_* or
    supports_* methods but the corresponding Protocol doesn't declare them.
    """

    @pytest.mark.parametrize("protocol,mixin", SQLITE_PROTOCOL_MIXIN_PAIRS)
    def test_mixin_public_methods_are_declared_in_protocol(self, protocol, mixin):
        """Every format_*/supports_*/get_* in Mixin must be declared in Protocol.

        Only checks methods defined on the Mixin itself (not inherited
        from object or other bases), and only public methods
        with the format_*/supports_*/get_*/detect_*/is_*/check_* prefix pattern.
        """
        proto_methods = get_all_protocol_methods(protocol)

        # Collect Mixin's own public method names matching the prefix pattern
        mixin_own_methods = set()
        for name in dir(mixin):
            if name.startswith("_"):
                continue
            if not (
                name.startswith("format_")
                or name.startswith("supports_")
                or name.startswith("get_")
                or name.startswith("detect_")
                or name.startswith("is_")
                or name.startswith("check_")
                or name.startswith("set_pragma_")
                or name.startswith("get_pragma_")
            ):
                continue
            # Only include methods defined on the mixin itself, not inherited
            if name in mixin.__dict__:
                mixin_own_methods.add(name)

        undeclared = mixin_own_methods - proto_methods
        assert not undeclared, (
            f"{mixin.__name__} implements these methods not declared in {protocol.__name__}: {undeclared}"
        )


class TestTheBackendOwnAnswersAreTheEffectiveOnes:
    """A backend mixin's method must resolve to a backend class.

    The other checks in this file are about the *declaration*: the mixin
    declares the method, and the protocol declares it too. This one is
    about the *resolution*. A core class that wins the MRO makes the
    backend's implementation dead code, and the answer a caller gets is
    core's rather than the backend's -- so the backend never says what it
    means about itself, and nothing else in the suite notices: the
    declaration is there either way.

    A protocol class is a declaration rather than an implementation (its
    body is ``...``), so a core class may legitimately precede it; only
    the mixins are held to this.
    """

    def test_no_backend_method_is_shadowed_by_a_core_class(self):
        mro = type(sqlite_dialect.SQLiteDialect()).__mro__
        own = "rhosocial.activerecord.backend.impl.sqlite"
        shadowed = []
        for klass in mro:
            if not klass.__module__.startswith(own):
                continue
            if not klass.__name__.endswith("Mixin"):
                continue
            for name in vars(klass):
                if not name.startswith(("format_", "supports_", "get_")):
                    continue
                if not callable(vars(klass)[name]):
                    continue
                winner = next((k for k in mro if name in k.__dict__), None)
                if winner is None or winner.__module__.startswith(own):
                    continue
                shadowed.append(f"{klass.__name__}.{name} -> {winner.__name__}")
        assert not shadowed, (
            "a core class wins these backend methods, so the backend's "
            f"implementation is dead code: {shadowed}"
        )
