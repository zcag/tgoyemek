"""Persistent config: auth token + default location.

Resolution order for any value is env var > config file. The config file lives at
``$XDG_CONFIG_HOME/tgoyemek/config.toml`` (``~/.config/tgoyemek/config.toml``).
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


def config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return Path(base) / "tgoyemek" / "config.toml"


@dataclass
class Location:
    lat: float
    lng: float
    label: str | None = None


@dataclass
class Config:
    token: str | None = None
    location: Location | None = None

    @classmethod
    def load(cls) -> "Config":
        data: dict = {}
        path = config_path()
        if path.exists():
            data = tomllib.loads(path.read_text())

        token = os.environ.get("TGO_TOKEN") or data.get("token")

        loc = None
        env_lat, env_lng = os.environ.get("TGO_LAT"), os.environ.get("TGO_LNG")
        if env_lat and env_lng:
            loc = Location(float(env_lat), float(env_lng), label="env")
        elif "location" in data:
            d = data["location"]
            loc = Location(float(d["lat"]), float(d["lng"]), d.get("label"))

        return cls(token=token, location=loc)

    def save(self) -> Path:
        path = config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        lines: list[str] = []
        if self.token:
            lines.append(f'token = "{self.token}"')
        if self.location:
            lines.append("")
            lines.append("[location]")
            lines.append(f"lat = {self.location.lat}")
            lines.append(f"lng = {self.location.lng}")
            if self.location.label:
                lines.append(f'label = "{self.location.label}"')
        path.write_text("\n".join(lines) + "\n")
        path.chmod(0o600)
        return path
