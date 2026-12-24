# tests/rhosocial/activerecord_test/feature/backend/core/test_procedure_parameters.py
"""Named-procedure parameters declared with PEP 563 string annotations.

A procedure module usually starts with ``from __future__ import annotations``,
which turns class annotations into strings. ``get_parameters()`` is what the CLI
uses to coerce ``--param key=value``, and feeding a raw string annotation to
``isinstance()`` used to raise ``TypeError`` instead of coercing the value.
"""

from __future__ import annotations

from rhosocial.activerecord.backend.named_expression.procedure import (
    Procedure,
    _coerce_param_value,
)


class SchemaProvision(Procedure):
    """A procedure with a typed parameter and a default."""

    schema: str = "llm"
    verbose: bool = False

    def run(self, ctx) -> None:  # pragma: no cover - never executed here
        raise NotImplementedError


def test_get_parameters_resolves_the_annotation_type() -> None:
    parameters = SchemaProvision.get_parameters()

    assert parameters["schema"]["annotation"] is str
    assert parameters["schema"]["default"] == "llm"
    assert parameters["verbose"]["annotation"] is bool


def test_cli_value_is_coerced_to_the_declared_type() -> None:
    annotation = SchemaProvision.get_parameters()["schema"]["annotation"]

    assert _coerce_param_value("public", annotation) == "public"
    assert _coerce_param_value("true", bool) is True


def test_unresolved_annotation_falls_back_to_the_raw_value() -> None:
    """A string annotation and an exotic construct must not raise."""

    assert _coerce_param_value("public", "str") == "public"
    assert _coerce_param_value("public", object()) == "public"
