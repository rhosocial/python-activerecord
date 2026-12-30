# src/rhosocial/activerecord/backend/migration/functions.py
"""Function-based migrations and their resolver.

A migration is a plain module-level function carrying :func:`migration`
metadata, not a class.  The metadata names the version and the prerequisite
versions; the function receives one :class:`MigrationContext` argument and
decides what to do for ``ctx.direction``.

Statements are typed expression nodes, never model-derived here: the function
body creates them from the core or the backend's own expression namespaces,
from named expressions, or from whatever derivation tooling the caller owns.
The backend never names an ActiveRecord concept, and the model-level
``create_table``/``drop_table``/``create_table_statement`` helpers do not
exist by design.

The class form is :class:`~rhosocial.activerecord.backend.migration.core.NamedMigration`
(``core.py``); those subclasses keep their existing meaning and are run by the
backend ``named-migration`` command.  This resolver accepts only function
FQNs of module-level ``@migration`` functions.
"""

from __future__ import annotations

import importlib
import inspect
from dataclasses import dataclass
from typing import Any, Callable, Optional, Sequence, Tuple

__all__ = [
    "MigrationInfo",
    "MigrationFunctionRef",
    "MigrationFunctionError",
    "migration",
    "resolve_migration_function",
]


class MigrationFunctionError(Exception):
    """Raised when a function FQN is not a usable migration function."""


@dataclass(frozen=True)
class MigrationInfo:
    """Metadata attached to a migration function."""

    version: str
    dependencies: Tuple[str, ...] = ()
    description: str = ""
    async_variant: str = ""


@dataclass(frozen=True)
class MigrationFunctionRef:
    """A resolved migration function and its declaration context."""

    fqn: str
    function: Callable[..., Any]
    info: MigrationInfo
    is_async: bool = False


def migration(
    version: str = "",
    *,
    dependencies: Sequence[str] = (),
    description: str = "",
    async_variant: str = "",
):
    """Mark a module-level function as a migration.

    Usage::

        from rhosocial.activerecord.backend.migration.core import MigrationDirection

        @migration("v001_archive_events", dependencies=())
        def archive_events(ctx):
            if ctx.direction is MigrationDirection.UP:
                # statements are typed expression nodes: created from the core or
                # the backend's expression namespaces, from named expressions,
                # or from the caller's own derivation tooling
                ctx.apply(*create_archive_table_statements(ctx.backend.dialect))
            else:
                ctx.apply(*drop_archive_table_statements(ctx.backend.dialect))

    ``create_archive_table_statements`` is the application's own helper (or a
    named-expression lookup) returning the typed nodes for the dialect in
    force; ``ctx.apply()`` executes them, or records them during a dry run.

    ``@migration`` without a version falls back to the function name, which is
    allowed but rarely unique enough to record reliably; pass a version.

    The decorator only attaches metadata.  Signature and duplicate version
    checks happen when the CLI resolves the FQN, so the same function may be
    imported without an available backend.
    """

    def decorate(target: Any) -> Any:
        if isinstance(target, (classmethod, staticmethod)):
            raise TypeError(
                "@migration decorates module-level functions; a class-hosted "
                "function is not a backend migration. Use a NamedMigration "
                "subclass for the class form."
            )
        if not inspect.isfunction(target):
            raise TypeError("@migration must decorate a function; " f"got {type(target).__name__}")
        resolved_version = version or target.__name__
        if not isinstance(resolved_version, str) or not resolved_version.strip():
            raise ValueError("@migration requires a non-empty version")
        if isinstance(dependencies, str) or not all(
            isinstance(item, str) and item.strip() for item in dependencies
        ):
            raise ValueError("@migration dependencies must be a sequence of non-empty strings")
        if not isinstance(async_variant, str):
            raise ValueError("@migration async_variant must be a function FQN string")
        if async_variant and not async_variant.strip():
            raise ValueError("@migration async_variant cannot be blank")
        info = MigrationInfo(
            version=resolved_version,
            dependencies=tuple(dependencies),
            description=description,
            async_variant=async_variant,
        )
        target.__migration__ = info
        return target

    return decorate


def _split_reference(reference: str) -> Tuple[str, str]:
    """Split ``module:function`` (or ``module.path.function``) into parts."""
    if ":" in reference:
        module_path, attribute = reference.rsplit(":", 1)
        if not module_path or not attribute:
            raise MigrationFunctionError(
                f'Invalid migration function reference "{reference}": '
                "expected module:function for a module-level @migration function"
            )
        return module_path, attribute

    parts = reference.split(".")
    if len(parts) < 2:
        raise MigrationFunctionError(
            f'Invalid migration function reference "{reference}": '
            "expected module:function for a module-level @migration function"
        )
    for index in range(len(parts) - 1, 0, -1):
        module_path = ".".join(parts[:index])
        attribute = ".".join(parts[index:])
        try:
            importlib.import_module(module_path)
        except ImportError:
            continue
        return module_path, attribute
    raise MigrationFunctionError(
        f'Cannot import a module from migration function reference "{reference}"'
    )


def _function_from_attribute(
    parent: Any, attribute: str, reference: str
) -> Tuple[Callable[..., Any], Callable[..., Any]]:
    """Read one attribute; return the callable and its metadata holder."""
    try:
        descriptor = inspect.getattr_static(parent, attribute)
    except AttributeError:
        raise MigrationFunctionError(
            f'Cannot resolve migration function "{reference}": ' f"no attribute {attribute!r}"
        ) from None

    if inspect.isfunction(descriptor):
        return descriptor, descriptor
    if inspect.isclass(descriptor):
        raise MigrationFunctionError(
            f'"{reference}" is a class, not a migration function. '
            "NamedMigration classes are run by the backend named-migration "
            "command, not by the migrate command"
        )
    if isinstance(descriptor, (classmethod, staticmethod)):
        raise MigrationFunctionError(
            f'"{reference}" is hosted on a class. Migration functions are '
            "module-level functions; use a NamedMigration subclass for the "
            "class form"
        )
    # ``getattr`` resolves other descriptors (properties, instances) in a
    # way that can have side effects; only plain functions are accepted.
    raise MigrationFunctionError(
        f'Cannot resolve migration function "{reference}": '
        f"{attribute!r} is {type(descriptor).__name__}, not a function"
    )


def _check_signature(function: Callable[..., Any], reference: str) -> None:
    try:
        parameters = list(inspect.signature(function).parameters.values())
    except (TypeError, ValueError):
        raise MigrationFunctionError(
            f'Migration function "{reference}" has no inspectable signature'
        ) from None
    positional = [
        parameter
        for parameter in parameters
        if parameter.kind
        in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        )
    ]
    required_keyword_only = [
        parameter
        for parameter in parameters
        if parameter.kind == inspect.Parameter.KEYWORD_ONLY
        and parameter.default is inspect.Parameter.empty
    ]
    varargs = [
        parameter
        for parameter in parameters
        if parameter.kind
        in (
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        )
    ]
    if len(positional) != 1 or required_keyword_only or varargs:
        raise MigrationFunctionError(
            f'Migration function "{reference}" must accept exactly one '
            "positional argument (ctx); all other arguments need defaults"
        )


def resolve_migration_function(
    reference: str,
    *,
    allowed_modules: Optional[Sequence[str]] = None,
) -> MigrationFunctionRef:
    """Resolve an FQN to a module-level migration-decorated function.

    Only module-level functions are accepted.  A class FQN (including
    ``NamedMigration``) or a class-hosted function is rejected; the class form
    is run by the backend ``named-migration`` command.
    """
    module_path, attribute = _split_reference(reference)

    if allowed_modules:
        allowed = tuple(allowed_modules)
        if not any(module_path == item or module_path.startswith(item + ".") for item in allowed):
            raise MigrationFunctionError(
                f'Migration function module "{module_path}" is not in the allowed '
                f"modules ({', '.join(allowed)})"
            )

    module = importlib.import_module(module_path)

    parent: Any = module
    function: Any = None
    holder: Any = None
    pieces = attribute.split(".")
    for index, part in enumerate(pieces):
        if isinstance(getattr(parent, part, None), type) and index < len(pieces) - 1:
            parent = getattr(parent, part)
            continue
        function, holder = _function_from_attribute(parent, part, reference)
        if index < len(pieces) - 1:
            raise MigrationFunctionError(
                f'Cannot resolve migration function "{reference}": '
                f"{part!r} is a function, not a container"
            )

    if function is None or holder is None:
        raise MigrationFunctionError(f'Cannot resolve migration function "{reference}"')

    info = getattr(holder, "__migration__", None)
    if not isinstance(info, MigrationInfo):
        if isinstance(getattr(parent, pieces[-1], None), type):
            raise MigrationFunctionError(
                f'"{reference}" is a class, not a migration function. '
                "NamedMigration classes are run by the backend named-migration "
                "command, not by the migrate command"
            )
        raise MigrationFunctionError(f'"{reference}" is not decorated with @migration')

    _check_signature(function, reference)

    return MigrationFunctionRef(
        fqn=reference,
        function=function,
        info=info,
        is_async=inspect.iscoroutinefunction(function),
    )
