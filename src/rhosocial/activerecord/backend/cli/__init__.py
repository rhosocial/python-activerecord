# src/rhosocial/activerecord/backend/cli/__init__.py
"""Shared backend-CLI helpers.

Backend command-line interfaces (``python -m rhosocial.activerecord.backend
.impl.<engine>``) live in their own repositories. This package holds the pieces
they share, so one command's vocabulary, request construction, output and exit
codes are written once while each backend keeps its own connection flags and
expression factories.
"""
