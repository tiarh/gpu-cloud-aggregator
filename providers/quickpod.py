"""QuickPod provider — public pricing API, no API key needed."""
import requests
from typing import List
from .base import BaseProvider, GPUInstance


class QuickPodProvider(BaseProvider):
    name = "quickpod"
    # Public API — no auth needed
    pricing_url = "https://api.quickpod.org/gpupricing"

    def search(self, gpu_name: str = None, **kwargs) -> List[GPUInstance]:
        """
        QuickPod public pricing API returns min/max price per GPU type.
        No live availability data — treat all as potentially available.
        Price returned is $/hr per GPU (not total instance).
        """
        try:
            r = requests.get(self.pricing_url, timeout=10)
            data = r.json()
            if not isinstance(data, list):
                return []

            results = []
            for item in data:
                name = item.get("gpu_name", "")
                price_min = float(item.get("min", 999))
                price_max = float(item.get("max", 999))
                # Average min/max as estimate
                price_est = (price_min + price_max) / 2

                if gpu_name and gpu_name.lower() not in name.lower():
                    continue

                # QuickPod shows prices per GPU; estimate 1 GPU instance
                results.append(GPUInstance(
                    provider=self.name,
                    instance_id=f"qp-{name.replace(' ', '-').replace('NVIDIA-','').replace('GeForce-','')}",
                    gpu_name=name.replace("NVIDIA ", "").replace("GeForce ", ""),
                    num_gpus=1,
                    price_per_hour=price_est,
                    location="US/EU (QuickPod)",
                    reliability=0.95,  # QuickPod doesn't expose reliability — assume good
                    inet_down=1000,
                    inet_up=1000,
                    rentable=True,  # Cannot detect real-time availability
                    rented=False,
                    raw=item,
                ))

            return results
        except Exception:
            return []

    def deploy(self, instance_id: str, image: str = "python", **kwargs) -> dict:
        """QuickPod requires web UI / signup — deploy not available via API."""
        return {
            "success": False,
            "error": "QuickPod deploy requires web UI. Visit https://quickpod.io to rent."
        }