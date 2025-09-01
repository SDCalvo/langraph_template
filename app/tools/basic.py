from datetime import datetime
from typing import Any

from langchain_core.tools import tool


@tool("get_time", return_direct=False)
def get_time(_: Any = None) -> str:
    """Return the current UTC time as an ISO 8601 string."""
    return datetime.utcnow().isoformat() + "Z"


