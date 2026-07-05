# Local dev: base + local overrides (DEBUG=True). No missing production.py fallback.

from .base import *

try:
  from .local import *
except ImportError:
  pass
