# src/rhosocial/activerecord/backend/dialect/mixins/user_defined_type.py
"""Composition base for UserDefinedTypeMixin. No own members."""

from .ddl_type import TypeMixin


class UserDefinedTypeMixin(TypeMixin):
    
    #: No group-level master gate: each member probe answers its own question.
    __capability_gate__ = False

    pass
