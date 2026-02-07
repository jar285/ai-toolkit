"""Sample Python file with mixed quality for testing code evaluation."""

import os
import sys  # noqa: F401 — unused import (deliberate quality issue)
import json

# Hardcoded secret (deliberate quality issue for testing)
API_KEY = "sk-1234567890abcdef"


def process_data(data):
    """Process data without type hints (deliberate quality issue)."""
    result = []
    for item in data:
        if item > 0:
            result.append(item * 2)
    return result


def fetch_url(url):
    """Fetch URL without error handling or timeout (deliberate quality issue)."""
    import urllib.request

    response = urllib.request.urlopen(url)
    return response.read()


class DataProcessor:
    """A well-structured class mixed with some issues."""

    def __init__(self, config_path: str) -> None:
        self.config = self._load_config(config_path)
        self.results: list[dict] = []

    def _load_config(self, path: str) -> dict:
        with open(path) as f:
            return json.load(f)

    def run(self) -> list[dict]:
        """Run processing pipeline."""
        raw = self.config.get("input", [])
        processed = process_data(raw)
        self.results = [{"value": v, "status": "ok"} for v in processed]
        return self.results


if __name__ == "__main__":
    # No argument validation (deliberate quality issue)
    proc = DataProcessor(sys.argv[1])
    output = proc.run()
    print(json.dumps(output))
