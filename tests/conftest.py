"""Set test secrets before application modules are imported."""

import os
import sys
from pathlib import Path

os.environ.setdefault("API_KEY", "test-key")
os.environ.setdefault("OPENROUTER_API_KEY", "test-openrouter-key")
os.environ.setdefault("TAVILY_API_KEY", "")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
