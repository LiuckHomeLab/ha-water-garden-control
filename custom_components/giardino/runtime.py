"""Runtime modulare: i moduli spenti non avviano motori né entità."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class WaterGardenRuntime:
    entry: Any
    modules: dict[str, bool]
    irrigation: Any | None = None
    home_water: Any | None = None

    @property
    def engine(self):
        """Compatibilità interna con il nome storico del motore."""
        return self.irrigation
