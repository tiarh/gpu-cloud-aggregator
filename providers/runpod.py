"""RunPod provider implementation."""
import os, requests
from typing import List, Optional
from .base import BaseProvider, GPUInstance


class RunPodProvider(BaseProvider):
    name = "runpod"
    base_url = "https://api.runpod.io/graphql"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def search(self, gpu_name: str = None, **kwargs) -> List[GPUInstance]:
        query = """
        query GetGpuTypes {
            gpuTypes {
                id
                displayName
                memoryInGb
                lowestPrice {
                    minimumBidPrice
                    uninterruptablePrice
                }
                available
            }
        }
        """
        try:
            r = requests.post(
                self.base_url,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={"query": query},
                timeout=15,
            )
            data = r.json()
            types = data.get("data", {}).get("gpuTypes", [])
            
            results = []
            for gpu in types:
                name = gpu.get("displayName", "")
                price = gpu.get("lowestPrice", {})
                if price:
                    ph = price.get("uninterruptablePrice") or price.get("minimumBidPrice")
                else:
                    ph = 999

                results.append(GPUInstance(
                    provider=self.name,
                    instance_id=gpu.get("id", ""),
                    gpu_name=name,
                    num_gpus=1,
                    price_per_hour=float(ph) if ph else 999,
                    location="US",  # RunPod doesn't expose specific datacenter in this query
                    reliability=1.0 if gpu.get("available") else 0,
                    inet_down=1000,
                    inet_up=1000,
                    rentable=bool(gpu.get("available")),
                    rented=False,
                    raw=gpu,
                ))
            return results
        except Exception as e:
            return []

    def deploy(self, instance_id: str, image: str = "runpod/pytorch", **kwargs) -> dict:
        """Deploy via RunPod API."""
        mutation = """
        mutation CreatePod($input: CreatePodInput!) {
            createPod(input: $input) {
                id
                status
            }
        }
        """
        variables = {
            "input": {
                "gpuTypeId": instance_id,
                "imageName": image,
                "containerDiskInGb": 50,
                "volumeInGb": 0,
            }
        }
        try:
            r = requests.post(
                self.base_url,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={"query": mutation, "variables": variables},
                timeout=15,
            )
            return r.json()
        except Exception as e:
            return {"error": str(e)}