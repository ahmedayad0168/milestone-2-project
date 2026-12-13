import os
import sys
from pathlib import Path

os.environ["API_KEY"] = "test-key"
os.environ["OPENROUTER_API_KEY"] = "test-openrouter-key"
os.environ["TAVILY_API_KEY"] = ""
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
