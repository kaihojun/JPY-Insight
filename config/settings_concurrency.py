from copy import deepcopy
from pathlib import Path
from tempfile import gettempdir
from uuid import uuid4

from .settings import *


DATABASES = deepcopy(DATABASES)

DATABASES["default"].setdefault("TEST", {})

DATABASES["default"]["TEST"]["NAME"] = str(
    Path(gettempdir())
    / f"jpy_insight_test_{uuid4().hex}.sqlite3"
)