"""Base provider interface."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class GPUInstance:
    provider: str
    instance_id: str
    gpu_name: str
    num_gpus: int
    price_per_hour: float
    location: str
    reliability: float
    inet_down: int  # Mbps
    inet_up: int    # Mbps
    image: str = "python"
    rentable: bool = True
    rented: bool = False
    raw: dict = None

    @property
    def price_per_hour_str(self) -> str:
        return f"${self.price_per_hour:.3f}/hr"


class BaseProvider(ABC):
    name: str = "base"
    api_key: Optional[str] = None

    @abstractmethod
    def search(self, gpu_name: str = None, **kwargs) -> List[GPUInstance]:
        """Search for available GPU instances."""
        pass

    @abstractmethod
    def deploy(self, instance_id: str, image: str = "python", **kwargs) -> dict:
        """Deploy to an instance."""
        pass

    def price_below(self, threshold: float) -> float:
        return self._price_threshold if hasattr(self, "_price_threshold") else 999

    def _parse(self, raw: dict) -> GPUInstance:
        """Convert provider-specific dict to GPUInstance."""
        return GPUInstance(
            provider=self.name,
            instance_id=str(raw.get("id", "")),
            gpu_name=raw.get("gpu_name", "unknown"),
            num_gpus=raw.get("num_gpus", 1),
            price_per_hour=raw.get("dph_total", 999),
            location=raw.get("geolocation", "unknown"),
            reliability=raw.get("reliability", 0),
            inet_down=raw.get("inet_down", 0),
            inet_up=raw.get("inet_up", 0),
            image=raw.get("image", "python"),
            rentable=raw.get("rentable", False),
            rented=raw.get("rented", False),
            raw=raw,
        )