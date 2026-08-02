import os
import re
from pathlib import Path
from typing import Any

import yaml


class ConfigLoader:
    def __init__(self, config_path: str | None = None):
        if config_path is None:
            config_path = str(Path(__file__).parent / "sources.yml")
        self.config_path = config_path
        self._config: dict | None = None

    def _resolve_env_vars(self, value: str) -> str:
        pattern = r"\$\{([^}]+)\}"
        def replace_env(match):
            env_expr = match.group(1)
            if ":" in env_expr:
                env_key, default = env_expr.split(":", 1)
            else:
                env_key, default = env_expr, ""
            return os.getenv(env_key.strip(), default.strip())
        return re.sub(pattern, replace_env, value)

    def _resolve_recursive(self, obj: Any) -> Any:
        if isinstance(obj, str):
            return self._resolve_env_vars(obj)
        elif isinstance(obj, dict):
            return {k: self._resolve_recursive(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._resolve_recursive(item) for item in obj]
        return obj

    def load(self) -> dict:
        if self._config is not None:
            return self._config
        with open(self.config_path, "r") as f:
            raw_config = yaml.safe_load(f)
        self._config = self._resolve_recursive(raw_config)
        return self._config

    @property
    def database(self) -> dict:
        return self.load().get("database", {})

    @property
    def pipeline(self) -> dict:
        return self.load().get("pipeline", {})

    @property
    def sources(self) -> dict:
        return self.load().get("sources", {})

    @property
    def raw_layer(self) -> dict:
        return self.load().get("raw_layer", {})

    @property
    def audit(self) -> dict:
        return self.load().get("audit", {})

    def get_source(self, source_name: str) -> dict | None:
        return self.sources.get(source_name)

    def get_enabled_sources(self) -> dict[str, dict]:
        return {
            name: config
            for name, config in self.sources.items()
            if config.get("enabled", True)
        }

    def get_source_url(self, source_name: str) -> str:
        source = self.get_source(source_name)
        if not source:
            raise ValueError(f"Unknown source: {source_name}")
        return source.get("base_url", "http://localhost:8000")

    def get_staging_table(self, source_name: str) -> str:
        source = self.get_source(source_name)
        if not source:
            raise ValueError(f"Unknown source: {source_name}")
        return source.get("staging_table", f"staging.{source_name}_data")

    def get_raw_table(self, source_name: str) -> str:
        source = self.get_source(source_name)
        if not source:
            raise ValueError(f"Unknown source: {source_name}")
        return source.get("raw_table", f"raw.{source_name}_data")


config_loader = ConfigLoader()
