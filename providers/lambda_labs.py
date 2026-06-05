"""Lambda Labs provider implementation."""
import requests
from typing import List
from .base import BaseProvider, GPUInstance


class LambdaProvider(BaseProvider):
    name = "lambda"
    base_url = "https://cloud.lambdal.com/docs/api"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def search(self, gpu_name: str = None, **kwargs) -> List[GPUInstance]:
        # Lambda Labs has a public instances page; using their REST API pattern
        try:
            r = requests.get(
                "https://cloud.lambdal.com/api/v1/instances/available",
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=15,
            )
            if r.status_code != 200:
                return []
            data = r.json()
            instances = data.get("instances", []) if isinstance(data, dict) else data
            
            results = []
            for inst in instances:
                gpu = inst.get("gpu", {})
                results.append(GPUInstance(
                    provider=self.name,
                    instance_id=str(inst.get("id", "")),
                    gpu_name=gpu.get("name", "unknown") if isinstance(gpu, dict) else str(gpu),
                    num_gpus=inst.get("gpu_count", 1),
                    price_per_hour=float(inst.get("price_cents_per_hour", 99900)) / 100,
                    location=inst.get("region", "unknown"),
                    reliability=0.99,
                    inet_down=inst.get("inet_down", 1000),
                    inet_up=inst.get("inet_up", 1000),
                    rentable=inst.get("status") == "available",
                    rented=False,
                    raw=inst,
                ))
            return results
        except Exception:
            return []

    def deploy(self, instance_id: str, image: str = "ubuntu20.04", **kwargs) -> dict:
        try:
            r = requests.post(
                f"https://cloud.lambdal.com/api/v1/instances/{instance_id}/start",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"image": image},
                timeout=15,
            )
            return r.json()
        except Exception as e:
            return {"error": str(e)}