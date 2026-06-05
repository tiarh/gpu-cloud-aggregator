# 🖥️ GPU Cloud Aggregator

> **One CLI to compare, monitor, and deploy GPU instances across all cloud providers.**

[![PyPI version](https://badge.fury.io/py/gpu-cloud-aggregator.svg)](https://badge.fury.io/py/gpu-cloud-aggregator)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Compare GPU prices across **Vast.ai**, **RunPod**, and **Lambda Labs** in one command. Get Telegram alerts when cheap instances appear. Deploy instantly — no web UI needed.

---

## ⚡ Features

- **🔍 Compare** — GPU price table across all providers, sortable by price / reliability / bandwidth
- **🚀 Deploy** — Auto-deploy to cheapest available instance below your price threshold
- **📡 Monitor** — Background poller with Telegram alerts when GPUs go on-sale
- **🔑 Config management** — `~/.gpucloud/config.yaml` for all API keys
- **🖥️ SSH config generator** — Auto-generate `~/.ssh/config` entries for active instances
- **📊 Status dashboard** — Show all running instances with live stats
- **🔄 Multi-provider** — Vast.ai, RunPod, Lambda Labs (extensible)

---

## 📦 Install

```bash
pip install gpu-cloud-aggregator
```

Or from source:
```bash
git clone https://github.com/tiarh/gpu-cloud-aggregator.git
cd gpu-cloud-aggregator
pip install -e .
```

---

## 🚀 Quick Start

### 1. Set your API keys

```bash
# Vast.ai
gpu config set --key providers.vast.api_key --value YOUR_VAST_API_KEY

# RunPod (optional)
gpu config set --key providers.runpod.api_key --value YOUR_RUNPOD_API_KEY

# Telegram alerts (optional)
gpu config set --key alerts.telegram.bot_token --value YOUR_BOT_TOKEN
gpu config set --key alerts.telegram.chat_id --value YOUR_CHAT_ID
```

Or via environment variables:
```bash
export VAST_API_KEY=your_vast_key
export RUNPOD_API_KEY=your_runpod_key
export TELEGRAM_BOT_TOKEN=your_bot_token
export TELEGRAM_CHAT_ID=your_chat_id
```

### 2. Compare GPU prices

```bash
# Cheapest RTX 5090 across all providers
gpu compare --gpu RTX_5090 --price-max 0.6

# All H100s sorted by reliability
gpu compare --gpu H100 --sort reliability

# Filter by location
gpu compare --gpu A100 --location "Korea"
```

### 3. Deploy instantly

```bash
# Deploy cheapest RTX 5090 under $0.60/hr
gpu deploy --gpu RTX_5090 --price-max 0.6 --image pytorch/pytorch

# Dry run (show target without deploying)
gpu deploy --gpu RTX_5090 --price-max 0.5 --dry-run
```

### 4. Monitor with Telegram alerts

```bash
# Check every 5 minutes, alert if RTX 5090 < $0.60/hr
gpu monitor --gpu RTX_5090 --price-max 0.6 --interval 300 --bg

# Run in foreground (see live output)
gpu monitor --gpu H100 --price-max 1.50 --interval 60
```

### 5. Manage running instances

```bash
# List all active instances
gpu status

# SSH config for active instances
gpu ssh-config --output ~/.ssh/gpu-hosts
```

---

## 📋 Command Reference

| Command | Description |
|---------|-------------|
| `gpu compare` | Compare GPU prices across providers |
| `gpu list` | Compact list of available instances |
| `gpu deploy` | Deploy to cheapest instance below threshold |
| `gpu monitor` | Background polling + Telegram alerts |
| `gpu status` | Show running instances |
| `gpu ssh-config` | Generate SSH config entries |
| `gpu config` | Manage API keys and settings |

### Compare options

```
--gpu          GPU name (e.g. RTX_5090, A100, H100, L40S)
--price-max    Max price in $/hr (default: 999)
--location     Filter by location substring
--sort         Sort by: price | reliability | inet_down (default: price)
--limit        Max rows to show (default: 30)
--providers    Comma-separated: vast,runpod,lambda (default: vast)
```

### Deploy options

```
--gpu          GPU name (required)
--price-max    Max price $/hr (default: 0.6)
--image        Docker image (default: pytorch/pytorch)
--provider     Provider: vast | runpod | lambda (default: vast)
--dry-run      Show target without deploying
```

### Monitor options

```
--gpu          GPU to monitor (default: RTX_5090)
--price-max    Alert threshold $/hr (default: 0.6)
--interval     Poll interval in seconds (default: 300)
--providers    Providers to check (default: vast)
--bg           Run as background daemon
```

---

## 🗂️ Config File

Stored at `~/.gpucloud/config.yaml`:

```yaml
providers:
  vast:
    api_key: your_vast_api_key
  runpod:
    api_key: your_runpod_api_key
alerts:
  telegram:
    bot_token: your_bot_token
    chat_id: "123456789"
defaults:
  price_threshold: 0.6
  poll_interval: 300
```

---

## 🏗️ Architecture

```
gpu-cloud-aggregator/
├── cli/
│   └── commands.py       # Typer CLI commands (compare, deploy, monitor, ...)
├── providers/
│   ├── base.py           # Abstract BaseProvider + GPUInstance dataclass
│   ├── vast.py           # Vast.ai API wrapper
│   ├── runpod.py         # RunPod GraphQL wrapper
│   └── lambda_labs.py    # Lambda Labs REST wrapper
├── utils/
│   ├── config.py         # YAML config loader/saver (~/.gpucloud/config.yaml)
│   ├── alerts.py         # Telegram notification helper
│   └── ssh.py            # SSH config generator
├── main.py               # Entry point
├── pyproject.toml
└── README.md
```

---

## ➕ Adding a New Provider

Implement `BaseProvider` and add to `PROVIDERS` dict in `cli/commands.py`:

```python
from providers.base import BaseProvider, GPUInstance

class MyProvider(BaseProvider):
    name = "myprovider"

    def search(self, gpu_name: str = None, **kwargs) -> List[GPUInstance]:
        # Fetch instances, return [GPUInstance(...)]
        pass

    def deploy(self, instance_id: str, image: str = "python", **kwargs) -> dict:
        # Launch instance, return {"success": True, "id": "..."}
        pass

# Register in cli/commands.py:
PROVIDERS = {
    "vast":    VastProvider,
    "runpod":  RunPodProvider,
    "lambda":  LambdaProvider,
    "myprovider": MyProvider,  # ← add here
}
```

---

## 🐛 Troubleshooting

**"No API key for vast"**
```bash
gpu config set --key providers.vast.api_key --value YOUR_KEY
```

**Telegram alerts not working**
- Make sure bot has been started (`/start`) by the user
- `chat_id` must be the user's Telegram ID (not the bot token)

**Vast.ai `rentable=False`**
- All cheap instances are currently rented/scalped
- Run `gpu monitor` to get notified the moment one becomes available

---

## 📄 License

MIT — use freely, contribute publicly.