"""The clean version (src/javagraph) under the names that research/flow/fuzz asks for."""
import sys
from pathlib import Path
import tree_sitter_java
from tree_sitter import Language
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from src.javagraph.reading import parse     # noqa: E402,F401
M_TYPE, M_NAME, M_START, M_END = 0, 1, 2, 3
LANG = Language(tree_sitter_java.language())
