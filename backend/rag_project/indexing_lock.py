"""Process-local lock shared by retrieval and active-index promotion."""
from threading import Lock, RLock

INDEX_LOCK = RLock()
PIPELINE_LOCK = Lock()
