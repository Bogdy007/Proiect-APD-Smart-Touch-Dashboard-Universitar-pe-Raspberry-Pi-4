"""Hardware metrics provider for the Raspberry Pi dashboard."""

from __future__ import annotations

import math
import socket
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import psutil

from src.backend.schemas import SystemMetrics

ONLINE_CHECK_URL = "https://connectivitycheck.gstatic.com/generate_204"
ONLINE_CHECK_TIMEOUT_S = 1.5
ONLINE_CACHE_TTL_S = 10.0
THERMAL_ZONE_PATH = Path("/sys/class/thermal/thermal_zone0/temp")
_MIB = 1024 * 1024


class RpiMetricsProvider:
    """Read CPU, memory, temperature and internet reachability metrics."""

    def __init__(self) -> None:
        self._online_lock = threading.Lock()
        self._online_checked_at = 0.0
        self._online = False

    def read(self) -> SystemMetrics:
        """Return a snapshot matching the backend's SystemMetrics contract."""
        memory = psutil.virtual_memory()
        return SystemMetrics(
            timestamp=datetime.now(timezone.utc),
            cpu_temp_c=self._cpu_temperature_c(),
            cpu_load_pct=round(psutil.cpu_percent(interval=0.1), 1),
            ram_used_mb=round(memory.used / _MIB, 1),
            ram_total_mb=round(memory.total / _MIB, 1),
            online=self._is_online(),
        )

    @staticmethod
    def _cpu_temperature_c() -> float | None:
        """Read a CPU/SoC temperature, falling back to Linux thermal zone 0."""
        try:
            sensors = psutil.sensors_temperatures(fahrenheit=False)
        except (AttributeError, NotImplementedError, OSError):
            sensors = {}

        preferred: list[float] = []
        fallback: list[float] = []
        for sensor_name, readings in (sensors or {}).items():
            for reading in readings:
                current = reading.current
                if current is None or not math.isfinite(current):
                    continue
                if not -50.0 <= current <= 150.0:
                    continue

                label = f"{sensor_name} {reading.label or ''}".lower()
                if any(name in label for name in ("cpu", "soc", "thermal", "core")):
                    preferred.append(float(current))
                else:
                    fallback.append(float(current))

        if preferred or fallback:
            return round((preferred or fallback)[0], 1)

        try:
            raw = THERMAL_ZONE_PATH.read_text(encoding="ascii").strip()
            value = float(raw)
            # Linux thermal-zone values are normally reported in millidegrees.
            temperature = value / 1000.0 if abs(value) > 1000 else value
        except (OSError, ValueError):
            return None

        if not math.isfinite(temperature) or not -50.0 <= temperature <= 150.0:
            return None
        return round(temperature, 1)

    def _is_online(self) -> bool:
        now = time.monotonic()
        with self._online_lock:
            if now - self._online_checked_at < ONLINE_CACHE_TTL_S:
                return self._online

            self._online = self._probe_internet()
            self._online_checked_at = time.monotonic()
            return self._online

    @staticmethod
    def _probe_internet() -> bool:
        """A 204 response means internet access works; captive portals differ."""
        request = Request(
            ONLINE_CHECK_URL,
            headers={"User-Agent": "SmartTouchDashboard/1.0"},
        )
        try:
            with urlopen(request, timeout=ONLINE_CHECK_TIMEOUT_S) as response:
                return response.status == 204
        except (OSError, TimeoutError, socket.timeout, ValueError):
            return False