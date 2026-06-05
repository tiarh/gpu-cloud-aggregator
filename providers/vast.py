"""Vast.ai provider implementation."""
import requests
from typing import List
from .base import BaseProvider, GPUInstance


class VastProvider(BaseProvider):
    name = "vast"
    base_url = "https://vast.ai/api/v0"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def search(self, gpu_name: str = None, **kwargs) -> List[GPUInstance]:
        params = {"order_by": "dph_total", "order_dir": "asc", "limit": 200}
        if gpu_name:
            params["gpu_name"] = gpu_name

        headers = {"Authorization": f"Bearer {self.api_key}", "User-Agent": "python-requests/2.31.0"}
        r = requests.get(f"{self.base_url}/bundles", headers=headers, params=params, timeout=15)
        offers = r.json().get("offers", [])

        return [self._parse(o) for o in offers if o.get("rentable") and not o.get("rented")]

    def deploy(self, instance_id: str, image: str = "python", **kwargs) -> dict:
        """Deploy via vastai CLI (API requires session cookie)."""
        import subprocess
        cmd = [
            "vastai", "create", "instance", instance_id,
            "--api-key", self.api_key,
            "--image", image,
            "--ssh",
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            return {"success": True, "output": result.stdout}
        return {"success": False, "error": result.stderr}

    def _parse(self, raw: dict) -> GPUInstance:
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
            rentable=raw.get("rentable", False),
            rented=raw.get("rented", False),
            raw=raw,
        )