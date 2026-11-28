import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict


class StorageError(Exception):
    """Raised when reading or writing library JSON storage fails."""


DEFAULT_DATA: Dict[str, list] = {
    "members": [],
    "resources": [],
    "loans": [],
}

REQUIRED_KEYS = ("members", "resources", "loans")


def _default_payload() -> Dict[str, Any]:
    return copy.deepcopy(DEFAULT_DATA)


class JSONStorage:
    def __init__(self, filepath: str = "data/library_data.json") -> None:
        self.filepath = Path(filepath)

    def _validate_payload(self, data: Any) -> Dict[str, Any]:
        if not isinstance(data, dict):
            raise StorageError("Malformed JSON structure: root value must be a JSON object.")

        for key in REQUIRED_KEYS:
            if key not in data:
                raise StorageError(f"Malformed JSON structure: missing '{key}' key.")
            if not isinstance(data[key], list):
                raise StorageError(f"Malformed JSON structure: '{key}' must be a list.")

        return data

    def load(self) -> Dict[str, Any]:
        try:
            if not self.filepath.exists():
                fresh = _default_payload()
                self.save(fresh)
                return _default_payload()

            content = self.filepath.read_text(encoding="utf-8").strip()
            if not content:
                fresh = _default_payload()
                self.save(fresh)
                return _default_payload()

            data = json.loads(content)
            return copy.deepcopy(self._validate_payload(data))
        except StorageError:
            raise
        except json.JSONDecodeError as exc:
            raise StorageError(f"Corrupted JSON file at {self.filepath}: {exc}") from exc
        except OSError as exc:
            raise StorageError(f"Unable to read {self.filepath}: {exc}") from exc

    def save(self, data: Dict[str, Any]) -> None:
        validated = self._validate_payload(data)
        temp_path: str | None = None

        try:
            serialized = json.dumps(validated, indent=4, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise StorageError(f"Invalid data for JSON serialization: {exc}") from exc

        try:
            self.filepath.parent.mkdir(parents=True, exist_ok=True)
            fd, temp_path = tempfile.mkstemp(dir=str(self.filepath.parent), suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                    tmp_file.write(serialized)
                    tmp_file.flush()
                    os.fsync(tmp_file.fileno())
                os.replace(temp_path, self.filepath)
                temp_path = None
            finally:
                if temp_path is not None and os.path.exists(temp_path):
                    os.remove(temp_path)
        except OSError as exc:
            raise StorageError(f"Unable to write to {self.filepath}: {exc}") from exc
