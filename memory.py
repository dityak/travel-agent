import json
from pathlib import Path
from typing import Any, Dict, Optional

class MemoryStore:
    """
    Simple per-session JSON-backed memory.
    Keys we store (demo):
      from, to, start_date, end_date,
      flight_options (list), selected_flight (dict),
      price (float), offer (dict), payment_method (str)
    """
    def __init__(self, session_id: str, base_dir: str = ".mem"):
        self.session_id = session_id
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.file = self.base_dir / f"{session_id}.json"
        if not self.file.exists():
            self._write({})

    def _read(self) -> Dict[str, Any]:
        if self.file.exists():
            return json.loads(self.file.read_text(encoding="utf-8"))
        return {}

    def _write(self, data: Dict[str, Any]) -> None:
        self.file.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def get(self, key: str, default: Optional[Any] = None) -> Any:
        return self._read().get(key, default)

    def set(self, key: str, value: Any) -> None:
        data = self._read()
        data[key] = value
        self._write(data)

    def all(self) -> Dict[str, Any]:
        return self._read()

    def reset(self) -> None:
        self._write({})
