# scripts/golden_vector_seeds_auto.py
"""Find any legal constructor input for a node, not a meaningful one.

The generic factory in ``golden_vector_full`` fills parameters from their
annotations. When a validator rejects those placeholders this module searches
a bounded candidate set drawn from the node's own source (string literals the
validator names), enum members, and minimal expression instances. The first
candidate that constructs, serializes and round-trips byte-identically wins.
"""

import collections.abc
import dataclasses
import enum
import inspect
import random
import re
import typing

from rhosocial.activerecord.backend.expression.bases.bases import BaseExpression


def _source_words(cls):
    """String literals named in the class module — usually its legal words."""
    try:
        source = inspect.getsource(inspect.getmodule(cls))
    except Exception:
        return []
    words = re.findall(r"['\"]([A-Za-z][A-Za-z0-9 _\-+]*?)['\"]", source)
    return list(dict.fromkeys(words))


def _minimal_of(cls, depth=0):
    """A minimal instance of *cls* from its constructor annotations."""
    if depth > 3 or not inspect.isclass(cls):
        return None
    hints = {}
    try:
        hints = typing.get_type_hints(cls.__init__)
    except Exception:
        pass
    kwargs = {}
    for name, parameter in inspect.signature(cls.__init__).parameters.items():
        if name in ("self", "dialect") or parameter.kind in (
            parameter.VAR_POSITIONAL,
            parameter.VAR_KEYWORD,
        ):
            continue
        if parameter.default is not parameter.empty:
            kwargs[name] = parameter.default
            continue
        annotation = hints.get(name, parameter.annotation)
        if isinstance(annotation, str):
            kwargs[name] = None
            continue
        origin = typing.get_origin(annotation)
        args = typing.get_args(annotation)
        if origin is typing.Union:
            annotation = next((item for item in args if item is not type(None)), annotation)
            origin, args = typing.get_origin(annotation), typing.get_args(annotation)
        if origin in (list, tuple, set, collections.abc.Sequence):
            kwargs[name] = []
        elif origin in (dict, collections.abc.Mapping):
            kwargs[name] = {}
        elif inspect.isclass(annotation) and issubclass(annotation, enum.Enum):
            kwargs[name] = list(annotation)[0]
        elif inspect.isclass(annotation) and issubclass(annotation, str):
            kwargs[name] = "x"
        elif inspect.isclass(annotation) and issubclass(annotation, int):
            kwargs[name] = 1
        elif inspect.isclass(annotation) and issubclass(annotation, BaseExpression):
            kwargs[name] = _minimal_of(annotation, depth + 1)
        else:
            kwargs[name] = None
    try:
        return cls(None, **kwargs)
    except Exception:
        return None


def _minimal_nodes():
    from rhosocial.activerecord.backend.expression.column_types.column import Column
    from rhosocial.activerecord.backend.expression.statements.dql import QueryStatement
    from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter

    return [Column(None, "x"), Parameter(None, 1), QueryStatement(None, select=[])]


def _candidate_values(annotation, words):
    if isinstance(annotation, str):
        # A forward reference the module's own get_type_hints could not resolve.
        return [*_minimal_nodes(), "x", 1, 0, None]
    origin = typing.get_origin(annotation)
    args = typing.get_args(annotation)
    if origin is typing.Union:
        annotation = next((item for item in args if item is not type(None)), annotation)
        origin, args = typing.get_origin(annotation), typing.get_args(annotation)
    if inspect.isclass(annotation):
        if issubclass(annotation, enum.Enum):
            return list(annotation)
        if dataclasses.is_dataclass(annotation):
            return [annotation()]
        if issubclass(annotation, str):
            return list(dict.fromkeys(words + ["x", "id", "a", "1", "DAY", "HOUR", "eq", "like"]))
        if issubclass(annotation, bool):
            return [False, True]
        if issubclass(annotation, int):
            return [1, 0, 2, -1]
        if issubclass(annotation, float):
            return [1.0, 0.0]
        if issubclass(annotation, (list, tuple)):
            return [[], [1], ["x"], _minimal_nodes()]
        if issubclass(annotation, dict):
            return [{}, {"x": "y"}]
        if issubclass(annotation, BaseExpression):
            return _minimal_nodes()
    if origin in (list, tuple, set, typing.List, collections.abc.Sequence):
        nodes = _minimal_nodes()
        pools = [[], [1], ["x"], [nodes[0]], nodes]
        if args and inspect.isclass(args[0]):
            element = _minimal_of(args[0])
            if element is not None:
                pools.append([element])
        return pools
    if origin in (dict, collections.abc.Mapping):
        return [{}, {"x": "y"}]
    return [None]


def _build(cls, values):
    kwargs = {}
    index = 0
    for name, parameter in inspect.signature(cls.__init__).parameters.items():
        if name in ("self", "dialect"):
            continue
        if parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
            continue
        kwargs[name] = values[index]
        index += 1
    return cls(None, **kwargs)


def find_instance(cls, validate, attempts=2500):
    """Return the first instance of *cls* that passes *validate*, or None."""
    words = _source_words(cls)
    parameters = [
        parameter
        for name, parameter in inspect.signature(cls.__init__).parameters.items()
        if name not in ("self", "dialect")
        and parameter.kind not in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD)
    ]
    hints = {}
    try:
        hints = typing.get_type_hints(cls.__init__)
    except Exception:
        pass
    namespace = vars(inspect.getmodule(cls))
    for parameter in parameters:
        annotation = hints.get(parameter.name, parameter.annotation)
        if isinstance(annotation, str):
            try:
                annotation = eval(annotation, namespace, namespace)  # noqa: S307 - local source
            except Exception:
                pass
        hints[parameter.name] = annotation
    pools = []
    for parameter in parameters:
        candidates = _candidate_values(hints.get(parameter.name, parameter.annotation), words)
        if parameter.default is not parameter.empty:
            merged = []
            for value in [parameter.default, *candidates]:
                if not any(value is item or value == item for item in merged):
                    merged.append(value)
            candidates = merged
        pools.append(candidates)
    if any(not pool for pool in pools):
        return None
    rng = random.Random(20261129)
    defaults = tuple(pool[0] for pool in pools)
    try:
        instance = _build(cls, defaults)
        if validate(instance):
            return instance
    except Exception:
        pass
    for _ in range(attempts):
        combination = tuple(rng.choice(pool) for pool in pools)
        try:
            instance = _build(cls, combination)
            if validate(instance):
                return instance
        except Exception as exc:
            for word in re.findall(r"['\"]([A-Za-z][A-Za-z0-9 _\-+]*?)['\"]", str(exc)):
                if word not in words:
                    words.append(word)
                    for index, parameter in enumerate(parameters):
                        annotation = hints.get(parameter.name)
                        if inspect.isclass(annotation) and issubclass(annotation, str):
                            pools[index].append(word)
    return None
