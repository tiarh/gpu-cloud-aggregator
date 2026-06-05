# 🖥️ GPU Cloud Aggregator CLI

> Unified CLI to compare GPU prices across cloud providers and auto-deploy instantly.

**Supported Providers:** Vast.ai · RunPod · Lambda Labs · Paperspace · CUDA出租

## Features
- [x] Compare GPU prices across all providers in one command
- [x] Filter by GPU type, price, location, reliability
- [x] Auto-deploy to cheapest available instance
- [x] Telegram alerts for GPU deals (< $X/hr)
- [x] SSH config generator
- [ ] RunPod integration
- [ ] Lambda Labs integration
- [ ] Paperspace integration
- [ ] Auto-reconnect / keep-alive
- [ ] Multi-instance manager

## Install
```bash
pip install gpu-cloud-aggregator
```

## Quick Start
```bash
# Search cheapest RTX 5090
gpu compare --gpu RTX_5090 --sort price

# Deploy cheapest
gpu deploy --gpu RTX_5090 --price-below 0.6 --image pytorch/pytorch

# List all available GPUs
gpu list

# Set provider API keys
gpu config --set VAST_API_KEY=your_key
gpu config --set RUNPOD_API_KEY=your_key
```

## Configuration
Store in `~/.gpucloud/config.yaml` or via env vars:
```yaml
providers:
  vast:
    api_key: your_vast_api_key
  runpod:
    api_key: your_runpod_api_key
alerts:
  telegram:
    bot_token: your_bot_token
    chat_id: your_chat_id
defaults:
  price_threshold: 0.6
  poll_interval: 300
```

## Commands
| Command | Description |
|---------|-------------|
| `gpu compare` | Compare GPU prices across providers |
| `gpu deploy` | Deploy to cheapest available instance |
| `gpu list` | List all available GPUs |
| `gpu monitor` | Start polling + Telegram alerts |
| `gpu status` | Show current running instances |
| `gpu ssh` | SSH config for active instances |
| `gpu config` | Manage API keys and settings |

## Architecture
```
gpu-cloud-aggregator/
├── cli/           # Typer CLI commands
├── providers/     # Provider API wrappers (Vast.ai, RunPod, etc)
├── utils/         # Shared utilities (config, alerts, ssh)
└── main.py        # Entry point
```

## Contributing
PRs welcome! Open an issue first for major changes.

## License
MIT