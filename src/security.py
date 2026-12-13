"""Guards for everything the model can control: file paths, URLs and math expressions."""

import ast
import ipaddress
import socket
from pathlib import Path
from urllib.parse import urlparse

import sympy as sp

from src.config import PROJECT_ROOT

ALLOWED_DIRS = ("knowledge", "data")


def resolve_workspace_path(user_path: str) -> Path:
    """Return the real path only if it is inside knowledge/ or data/."""
    path = (PROJECT_ROOT / user_path).resolve()  # also follows symlinks and '..'
    if not any(path.is_relative_to((PROJECT_ROOT / d).resolve()) for d in ALLOWED_DIRS):
        raise PermissionError(f"Access denied. Only these folders are readable: {', '.join(ALLOWED_DIRS)}")
    return path


def validate_public_url(url: str) -> str:
    """Block non-HTTP URLs and hosts that resolve to private or internal addresses."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("URL must start with http:// or https://")
    for info in socket.getaddrinfo(parsed.hostname, parsed.port or 80, proto=socket.IPPROTO_TCP):
        if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
            raise ValueError("URL points to a private or internal address")
    return url


_FUNCTIONS = {"sqrt": sp.sqrt, "log": sp.log, "ln": sp.log, "exp": sp.exp, "abs": sp.Abs,
              "min": sp.Min, "max": sp.Max}
_CONSTANTS = {"pi": sp.pi, "E": sp.E}
_OPERATORS = {
    ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b,
    ast.Mod: lambda a, b: a % b, ast.Pow: lambda a, b: a ** b,
}


def parse_math(text: str) -> sp.Expr:
    """Convert a math string to SymPy by walking its syntax tree. Nothing is ever eval'd."""
    if len(text) > 300:
        raise ValueError("Expression is too long")

    def walk(node: ast.AST) -> sp.Expr:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return sp.Integer(node.value) if isinstance(node.value, int) else sp.Float(node.value)
        if isinstance(node, ast.Name) and not node.id.startswith("_") and len(node.id) <= 12:
            return _CONSTANTS.get(node.id, sp.Symbol(node.id))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = walk(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Pow) and right.is_number:
                # stops inputs such as 9**9**9 from freezing the server
                if abs(sp.N(right)) > 1000 or (left.is_number and abs(sp.N(left)) > 1e12):
                    raise ValueError("Power is too large")
            return _OPERATORS[type(node.op)](left, right)
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id in _FUNCTIONS and not node.keywords):
            return _FUNCTIONS[node.func.id](*[walk(a) for a in node.args])
        raise ValueError("Unsupported syntax in expression")

    return walk(ast.parse(text.replace("^", "**").strip(), mode="eval").body)
