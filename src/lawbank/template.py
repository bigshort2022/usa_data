"""Tiny safe templating for question items: "{coupon * 10 / price * 100 : .2f}".

Expressions may use numbers, the item's parameters, + - * / // % **, unary minus,
and round/min/max/abs. Nothing else is evaluated.
"""
from __future__ import annotations

import ast
import itertools
import operator as op
import re

_OPS = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
        ast.FloorDiv: op.floordiv, ast.Mod: op.mod, ast.Pow: op.pow}
_FUNCS = {"round": round, "min": min, "max": max, "abs": abs}
_FIELD = re.compile(r"\{([^{}]+)\}")


def _ev(node, env):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in env:
            raise ValueError(f"unknown name '{node.id}'")
        return env[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_ev(node.left, env), _ev(node.right, env))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_ev(node.operand, env)
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in _FUNCS and not node.keywords):
        return _FUNCS[node.func.id](*[_ev(a, env) for a in node.args])
    raise ValueError("expression not allowed")


def evaluate(expr: str, env: dict):
    return _ev(ast.parse(expr.strip(), mode="eval").body, env)


def _fmt(value, spec):
    if spec:
        return format(value, spec.strip())
    if isinstance(value, float):
        return f"{value:,.2f}".rstrip("0").rstrip(".")
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def render(text: str, env: dict) -> str:
    def sub(m):
        expr, _, spec = m.group(1).partition(":")
        return _fmt(evaluate(expr, env), spec)
    return _FIELD.sub(sub, str(text))


def combos(params: dict | None):
    if not params:
        yield {}
        return
    keys = list(params)
    for values in itertools.product(*[params[k] for k in keys]):
        yield dict(zip(keys, values))
