#!/usr/bin/env python3
# .claude/skills/dev-suggestion-contract/scripts/check_suggestion_contracts.py
"""Static checker for backend-suggestion formal definitions.

Codifies the signature contract: protocols expose only ``suggest_*`` actions,
arguments are typed value objects (never a generic ``context`` dict), suggestion
values are frozen, implementations keep the protocol's return *kind*, and the
suggestion layer does not query the database or embed raw SQL.

Dependency-free (stdlib only), AST based: it never imports the code it scans.
Exit 0 = clean, 1 = findings. ``--json`` emits machine-readable findings.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

RULES: Dict[str, str] = {
    "SG-01": "协议类只允许 suggest_* 动作（不得出现 supports_/format_ 等其它动作）",
    "SG-02": "suggest_* 参数形态：零参查表 / 单个带注解值对象 / 分区动词恰好 (strategy, plan)",
    "SG-03": "禁止 context / ctx 这类通用上下文参数",
    "SG-04": "参数必须有类型注解，且不得为 Any",
    "SG-05": "协议与后端实现的方法必须有返回类型注解",
    "SG-06": "建议值对象与请求对象必须是 frozen dataclass",
    "SG-07": "后端实现的返回类型不得退化为裸 str / dict / list（应返回建议值对象）",
    "SG-08": "suggestion 模块不得含 SQL 文本、RawSQL 或数据库查询调用",
    "SG-09": "方言 bases 中的建议协议必须排在实现 mixin 之后",
    "SG-10": "禁止 *args / **kwargs",
    "SG-11": "suggest_* 实现必须位于固定命名空间：core backend.suggestion / 各后端 backend.impl.<name>.suggestion",
}

CHECK_NAMESPACE = False

SKIP_DIRS = {
    ".git",
    ".venv",
    ".venv3.14",
    ".venv3.15",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "tests",
    "test",
    ".worktree",
    "node_modules",
}

FROZEN_HINT = re.compile(r"Suggestion|Request|Advice")
BARE_RETURN = re.compile(r"^(str|dict|list|tuple|Dict|List|Tuple|Set|Any)\b", re.I)


def finding(rule: str, path: Path, line: int, message: str) -> Dict[str, Any]:
    return {
        "rule": rule,
        "path": str(path),
        "line": line,
        "message": message,
        "description": RULES[rule],
    }


def annotation_text(node: Optional[ast.expr]) -> str:
    if node is None:
        return ""
    try:
        return ast.unparse(node).strip().strip("'\"")
    except Exception:  # pragma: no cover - defensive on exotic AST
        return ""


def iter_sources(roots: Iterable[Path]) -> Iterable[Path]:
    for root in roots:
        root = root.resolve()
        if root.is_file() and root.suffix == ".py":
            yield root
            continue
        for path in root.rglob("*.py"):
            rel = path.relative_to(root)
            if any(part in SKIP_DIRS or part.startswith(".venv") for part in rel.parts):
                continue
            yield path


def real_args(method: ast.FunctionDef) -> List[ast.arg]:
    args = method.args.args
    if args and args[0].arg in ("self", "cls"):
        return list(args[1:])
    return list(args)


def check_signature(
    method: ast.FunctionDef,
    path: Path,
    *,
    is_protocol: bool,
    findings: List[Dict[str, Any]],
) -> None:
    prefix = f"{method.name}()"
    a = method.args
    if a.vararg is not None or a.kwarg is not None or a.kwonlyargs:
        findings.append(finding("SG-10", path, method.lineno, f"{prefix}: 出现 *args/**kwargs"))
    params = real_args(method)
    for p in params:
        if p.arg in ("context", "ctx"):
            findings.append(
                finding("SG-03", path, method.lineno, f"{prefix}: 通用上下文参数 '{p.arg}'")
            )
        text = annotation_text(p.annotation)
        if not text:
            findings.append(
                finding("SG-04", path, method.lineno, f"{prefix}: 参数 '{p.arg}' 缺少类型注解")
            )
        elif text == "Any" or text.endswith(".Any"):
            findings.append(
                finding("SG-04", path, method.lineno, f"{prefix}: 参数 '{p.arg}' 标注为 Any")
            )
    ret = annotation_text(method.returns)
    if not ret:
        findings.append(finding("SG-05", path, method.lineno, f"{prefix}: 缺少返回类型注解"))
    if is_protocol:
        names = [p.arg for p in params]
        if len(names) > 2:
            findings.append(
                finding("SG-02", path, method.lineno, f"{prefix}: 参数个数 {len(names)} > 2")
            )
        elif len(names) == 2 and names != ["strategy", "plan"]:
            findings.append(
                finding("SG-02", path, method.lineno, f"{prefix}: 双参形态应为 (strategy, plan)，实际 {names}")
            )


def is_frozen_dataclass(class_node: ast.ClassDef) -> bool:
    for dec in class_node.decorator_list:
        if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Name) and dec.func.id == "dataclass":
            for kw in dec.keywords:
                if kw.arg == "frozen" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    return True
            return False
        if isinstance(dec, ast.Attribute) and dec.attr == "dataclass":
            return False
    return False


def has_dataclass(class_node: ast.ClassDef) -> bool:
    for dec in class_node.decorator_list:
        if isinstance(dec, ast.Name) and dec.id == "dataclass":
            return True
        if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Name) and dec.func.id == "dataclass":
            return True
        if isinstance(dec, ast.Attribute) and dec.attr == "dataclass":
            return True
    return False


def _in_fixed_namespace(path: Path) -> bool:
    """Whether a suggest_* definition sits in the mandated package.

    Allowed: the definition layer ``backend/suggestion`` and each backend's
    ``backend/impl/<name>/suggestion``. Two consumer-side entry points are
    explicitly exempt: the migration facade and the type-adaption aggregator;
    they are not part of the suggestion mechanism itself.
    """
    parts = path.parts
    if "suggestion" in parts:
        return True
    if "migration" in parts and path.name == "context.py":
        return True
    if "base" in parts and path.name == "type_adaption.py":
        return True
    return False


def collect_protocol_returns(tree: ast.Module, protocol_returns: Dict[str, str]) -> None:
    """First pass: learn the return shape promised by every protocol method."""
    for node in tree.body:
        if not isinstance(node, ast.ClassDef) or not node.name.endswith("SuggestionSupport"):
            continue
        for member in node.body:
            if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)) and member.name.startswith("suggest_"):
                ret = annotation_text(member.returns)
                if member.name not in protocol_returns or len(ret) > len(protocol_returns[member.name]):
                    protocol_returns[member.name] = ret


def check_file(
    path: Path,
    source: str,
    tree: ast.Module,
    protocol_returns: Dict[str, str],
    findings: List[Dict[str, Any]],
    check_namespace: bool = False,
) -> None:
    parts = set(path.parts)
    in_protocols = "protocols" in parts and "suggestion" in parts
    in_definitions = "definitions" in parts and "suggestion" in parts
    in_suggestion = "suggestion" in parts

    protocol_method_ids: set = set()

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            if node.name.endswith("SuggestionSupport") or (
                in_protocols and any(
                    isinstance(dec, ast.Name) and dec.id == "Protocol" for dec in node.decorator_list
                )
            ):
                for member in node.body:
                    if not isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        continue
                    if member.name.startswith("_"):
                        continue
                    if not member.name.startswith("suggest_"):
                        findings.append(
                            finding("SG-01", path, member.lineno, f"{node.name}: 非 suggest_* 动作 '{member.name}'")
                        )
                        continue
                    check_signature(member, path, is_protocol=True, findings=findings)
                    protocol_method_ids.add(id(member))

            if (in_definitions or (in_suggestion and FROZEN_HINT.search(node.name))) and has_dataclass(node):
                if not is_frozen_dataclass(node):
                    findings.append(
                        finding("SG-06", path, node.lineno, f"{node.name}: @dataclass 未标注 frozen=True")
                    )

            if node.name.endswith("Dialect"):
                bases = [annotation_text(b) for b in node.bases]
                # A core suggestion protocol base renders `...` (a no-op body):
                # if it precedes the backend mixin that answers it, the
                # protocol body wins the MRO and the answer vanishes. So the
                # invariant is "protocol after implementation", not "suggestion
                # mixins first" -- backends legitimately pair each backend
                # mixin with the core bundle it overrides further down.
                mixins_idx = [
                    i
                    for i, b in enumerate(bases)
                    if "Suggestion" in b and not b.endswith("SuggestionSupport")
                ]
                protocol_idx = [i for i, b in enumerate(bases) if b.endswith("SuggestionSupport")]
                if mixins_idx and protocol_idx and min(protocol_idx) < min(mixins_idx):
                    findings.append(
                        finding(
                            "SG-09",
                            path,
                            node.lineno,
                            (
                                f"{node.name}: 建议协议基类排在实现 mixin 之前"
                                f"（协议 {min(protocol_idx)}，实现 {min(mixins_idx)}）"
                            ),
                        )
                    )

    # A protocol *declaration* is a statement, not an implementation: it
    # belongs to the declaration layer (core ``backend.suggestion.protocols``
    # or a backend's own ``protocols/`` package), not to the fixed
    # implementation namespace. Skip ``...``-bodied declarations.
    def _is_declaration(node: ast.AST) -> bool:
        for dec in getattr(node, "decorator_list", []):
            name = dec.id if isinstance(dec, ast.Name) else getattr(dec, "attr", "")
            if name == "Protocol" or name == "runtime_checkable":
                return True
        return False

    if not in_protocols and not in_definitions:
        declaration_ids: set = set()
        for sub in ast.walk(tree):
            if isinstance(sub, ast.ClassDef) and _is_declaration(sub):
                for member in sub.body:
                    if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        declaration_ids.add(id(member))
        for node in ast.walk(tree):
            if id(node) in protocol_method_ids or id(node) in declaration_ids:
                continue
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not node.name.startswith("suggest_"):
                continue
            check_signature(node, path, is_protocol=False, findings=findings)
            if check_namespace and not _in_fixed_namespace(path):
                findings.append(
                    finding(
                        "SG-11",
                        path,
                        node.lineno,
                        f"{node.name}(): 实现不在固定命名空间（应位于 .../suggestion/ 包）",
                    )
                )
            ret = annotation_text(node.returns)
            proto_ret = protocol_returns.get(node.name, "")
            if proto_ret and FROZEN_HINT.search(proto_ret) and BARE_RETURN.match(ret):
                findings.append(
                    finding(
                        "SG-07",
                        path,
                        node.lineno,
                        f"{node.name}(): 协议返回 {proto_ret}，实现返回裸类型 {ret or '<无注解>'}",
                    )
                )

    if in_suggestion:
        lowered = source.lower()
        for token in ("rawsql", "rawsqlpredicate", "select ", "execute(", "system."):
            if token in lowered:
                line = lowered[: lowered.index(token)].count("\n") + 1
                findings.append(
                    finding("SG-08", path, line, f"suggestion 模块出现禁用内容 '{token.strip()}'")
                )


def main() -> int:
    parser = argparse.ArgumentParser(description="Check backend-suggestion formal definitions")
    parser.add_argument("roots", nargs="*", type=Path, help="repository roots or .py files")
    parser.add_argument("--json", action="store_true", help="emit JSON findings")
    parser.add_argument("--cheatsheet", action="store_true", help="print rule table and exit")
    parser.add_argument(
        "--check-namespace",
        action="store_true",
        help="also enforce SG-11 (fixed suggestion namespace); opt-in",
    )
    args = parser.parse_args()

    check_namespace = args.check_namespace

    if args.cheatsheet:
        for key, text in RULES.items():
            print(f"{key}: {text}")
        return 0
    if not args.roots:
        parser.error("at least one root is required unless --cheatsheet is used")

    findings: List[Dict[str, Any]] = []
    protocol_returns: Dict[str, str] = {}
    parsed: List[Tuple[Path, str, ast.Module]] = []
    for path in sorted(iter_sources(args.roots)):
        try:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(path))
        except (SyntaxError, UnicodeDecodeError) as exc:  # pragma: no cover
            findings.append(
                {
                    "rule": "SG-00",
                    "path": str(path),
                    "line": 0,
                    "message": f"无法解析: {exc}",
                    "description": "parse error",
                }
            )
            continue
        parsed.append((path, source, tree))
    for _path, _source, tree in parsed:
        collect_protocol_returns(tree, protocol_returns)
    for path, source, tree in parsed:
        check_file(path, source, tree, protocol_returns, findings, check_namespace)

    findings.sort(key=lambda f: (f["rule"], f["path"], f["line"]))

    if args.json:
        print(json.dumps({"findings": findings, "count": len(findings)}, ensure_ascii=False, indent=2))
    else:
        if not findings:
            print("OK: backend suggestion definitions satisfy the signature contract")
        else:
            print(f"Found {len(findings)} finding(s):")
            for f in findings:
                print(f"  [{f['rule']}] {f['path']}:{f['line']} {f['message']}")
            counts: Dict[str, int] = {}
            for f in findings:
                counts[f["rule"]] = counts.get(f["rule"], 0) + 1
            print("By rule: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
