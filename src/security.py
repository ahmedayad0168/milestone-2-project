"""Security helpers for workspace file access, external URLs, and safe math parsing."""

import ast
import ipaddress
import math
import socket
from pathlib import Path
from urllib.parse import urlparse

import sympy as sp

from src.config import PROJECT_ROOT

ALLOWED_DIRS = ("knowledge", "data")


def resolve_workspace_path(user_path: str) -> Path:
    """Resolve a path only when its final target is inside knowledge/ or data/."""
    if not user_path or not user_path.strip():
        raise PermissionError("Access denied. Provide a file inside knowledge/ or data/.")
    path = (PROJECT_ROOT / user_path).resolve()
    allowed_roots = [(PROJECT_ROOT / folder).resolve() for folder in ALLOWED_DIRS]
    if not any(path.is_relative_to(root) for root in allowed_roots):
        raise PermissionError(f"Access denied. Only these folders are readable: {', '.join(ALLOWED_DIRS)}")
    return path


def validate_public_url(url: str) -> str:
    """Allow only HTTP(S) URLs whose hostname resolves exclusively to public IPs.

    Redirects must be followed manually and this function called for every hop.
    Network-level egress restrictions are still recommended to mitigate DNS rebinding.
    """
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("URL must be an absolute http:// or https:// URL")
    if parsed.username or parsed.password:
        raise ValueError("URLs containing embedded credentials are not allowed")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise ValueError("URL contains an invalid port") from exc
    if not 1 <= port <= 65535:
        raise ValueError("URL contains an invalid port")

    host = parsed.hostname.rstrip(".")
    try:
        literal_ip = ipaddress.ip_address(host)
        addresses = [literal_ip]
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP, type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise ValueError(f"Unable to resolve URL hostname: {host}") from exc
        addresses = [ipaddress.ip_address(info[4][0].split("%")[0]) for info in infos]

    if not addresses:
        raise ValueError("URL hostname did not resolve to an address")
    if any(not address.is_global for address in addresses):
        raise ValueError("URL points to a private, local, or reserved address")
    return url


_FUNCTIONS = {
    "sqrt": sp.sqrt,
    "log": sp.log,
    "ln": sp.log,
    "exp": sp.exp,
    "abs": sp.Abs,
    "min": sp.Min,
    "max": sp.Max,
}
_CONSTANTS = {"pi": sp.pi, "E": sp.E}
_OPERATORS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.Mod: lambda a, b: a % b,
    ast.Pow: lambda a, b: a**b,
}


def parse_math(text: str) -> sp.Expr:
    """Convert a restricted arithmetic expression to SymPy without eval/exec."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Expression is empty")
    if len(text) > 300:
        raise ValueError("Expression is too long")

    try:
        parsed = ast.parse(text.replace("^", "**").strip(), mode="eval")
    except (SyntaxError, ValueError) as exc:
        raise ValueError("Invalid mathematical expression") from exc

    def walk(node: ast.AST) -> sp.Expr:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            if isinstance(node.value, float) and not math.isfinite(node.value):
                raise ValueError("Non-finite numbers are not allowed")
            if abs(float(node.value)) > 1e12:
                raise ValueError("Numeric literal is too large")
            return sp.Integer(node.value) if isinstance(node.value, int) else sp.Float(node.value)
        if isinstance(node, ast.Name) and not node.id.startswith("_") and len(node.id) <= 12:
            return _CONSTANTS.get(node.id, sp.Symbol(node.id))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = walk(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Pow) and right.is_number:
                try:
                    exponent = float(sp.N(right))
                except (TypeError, ValueError, OverflowError) as exc:
                    raise ValueError("Invalid exponent") from exc
                if abs(exponent) > 100 or (left.is_number and abs(float(sp.N(left))) > 1e12):
                    raise ValueError("Power is too large")
            return _OPERATORS[type(node.op)](left, right)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCTIONS and not node.keywords:
            if len(node.args) not in (1, 2):
                raise ValueError("Function expects one or two arguments")
            return _FUNCTIONS[node.func.id](*[walk(arg) for arg in node.args])
        raise ValueError("Unsupported syntax in expression")

    return walk(parsed.body)
