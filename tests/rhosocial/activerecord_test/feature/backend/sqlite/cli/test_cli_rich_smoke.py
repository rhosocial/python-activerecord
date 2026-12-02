# tests/rhosocial/activerecord_test/feature/backend/sqlite/cli/test_cli_rich_smoke.py
"""The with-rich smoke set: a table reached the console, and that is all.

``rich`` is optional. With it installed the default format renders a table or a
panel; without it the same command emits JSON. The two states divide the coverage
rather than repeat it -- every content assertion lives on the no-rich side, in the
modules marked ``pytestmark = no_rich``.

So these tests deliberately say nothing about *what* the command reports. A console
lays a table out to its own width and truncates wide cells, which makes "the cell
says this" an unstable assertion; and a reader of a table is not reading text.
What the claim reduces to is: the rich path was taken and a renderable reached the
console. One test per notable command, so the path is exercised somewhere without
turning the rich run into a second copy of the content suite.
"""

import io
import sqlite3
from contextlib import redirect_stderr, redirect_stdout

from support.rich_env import requires_rich

pytestmark = requires_rich


def _run(argv):
    """Run the backend CLI in-process and return its stdout."""
    from rhosocial.activerecord.backend.impl.sqlite.__main__ import main

    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        try:
            main(argv)
        except SystemExit:
            pass
    return out.getvalue()


def _assert_frame(text):
    frame = [char for char in ("┌", "└", "├", "─") if char in text]
    assert len(frame) >= 2, "a table frame was expected:\n" + text


def test_info_renders_with_styling():
    """``info`` prints styled output when rich is present.

    It renders headings and progress bars rather than one table, so the marker of
    the rich path is an SGR escape sequence -- the console's own styling, not any
    particular words.
    """
    out = _run(["info"])
    assert "\x1b[" in out, "rich styling was expected:\n" + out


def test_status_renders_a_table():
    """``status`` puts a frame on the console when rich is present."""
    _assert_frame(_run(["status"]))


def test_introspect_renders_a_table(tmp_path):
    """``introspect`` puts a frame on the console when rich is present."""
    db = tmp_path / "smoke.sqlite3"
    connection = sqlite3.connect(db)
    connection.execute("CREATE TABLE smoke (id INTEGER PRIMARY KEY, name TEXT)")
    connection.commit()
    connection.close()

    _assert_frame(_run(["introspect", "--db-file", str(db), "tables"]))
