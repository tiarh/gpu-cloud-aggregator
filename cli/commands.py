"""GPU Cloud Aggregator CLI — Typer-based."""
import os, sys
import typer
from rich.console import Console
from rich.table import Table
from rich import print as rprint
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from providers.vast import VastProvider
from utils.config import load_config, save_config
from utils.alerts import send_telegram

app = typer.Typer(help="🖥️ GPU Cloud Aggregator CLI")
console = Console()


@app.command()
def compare(
    gpu: str = typer.Option(None, "--gpu", help="GPU name filter (e.g. RTX_5090, A100)"),
    price_max: float = typer.Option(999.0, "--price-max", help="Max price $/hr"),
    location: str = typer.Option(None, "--location", help="Filter by location"),
    sort_by: str = typer.Option("price", "--sort", help="Sort by: price, reliability, inet"),
    limit: int = typer.Option(20, "--limit", help="Max results"),
    providers: str = typer.Option("vast", "--providers", help="Comma-separated providers"),
):
    """Compare GPU prices across cloud providers."""
    config = load_config()
    results = []

    if "vast" in providers:
        key = config.get("providers", {}).get("vast", {}).get("api_key") or os.getenv("VAST_API_KEY")
        if key:
            provider = VastProvider(key)
            instances = provider.search(gpu_name=gpu)
            for inst in instances:
                inst._provider_name = "vast"
            results.extend(instances)

    # Sort
    sort_map = {"price": lambda x: x.price_per_hour, "reliability": lambda x: x.reliability, "inet": lambda x: x.inet_down}
    results.sort(key=sort_map.get(sort_by, lambda x: x.price_per_hour))

    # Filter
    if price_max < 999:
        results = [r for r in results if r.price_per_hour <= price_max]
    if location:
        results = [r for r in results if location.lower() in r.location.lower()]

    results = results[:limit]

    table = Table(title=f"GPU Instances — {gpu or 'ALL'} (sorted by {sort_by})")
    table.add_column("Price", style="green")
    table.add_column("GPU", style="cyan")
    table.add_column("Provider", style="magenta")
    table.add_column("Location", style="yellow")
    table.add_column("Reliability", style="blue")
    table.add_column("Instance ID")

    for inst in results:
        table.add_row(
            f"${inst.price_per_hour:.3f}/hr",
            f"{inst.num_gpus}x {inst.gpu_name}",
            inst.provider,
            inst.location,
            f"{inst.reliability:.1%}",
            inst.instance_id,
        )

    console.print(table)
    if not results:
        console.print("[yellow]No instances found matching criteria.[/yellow]")


@app.command()
def deploy(
    gpu: str = typer.Option(..., "--gpu", help="GPU name (required)"),
    price_max: float = typer.Option(0.6, "--price-max", help="Max price $/hr"),
    image: str = typer.Option("pytorch/pytorch", "--image", help="Docker image"),
    provider: str = typer.Option("vast", "--provider", help="Provider to use"),
    api_key: Optional[str] = typer.Option(None, "--api-key", help="Override API key"),
):
    """Deploy to cheapest available instance."""
    config = load_config()
    key = api_key or config.get("providers", {}).get(provider, {}).get("api_key") or os.getenv(f"{provider.upper()}_API_KEY")

    if not key:
        console.print(f"[red]API key for {provider} not found. Set via: gpu config --set {provider.upper()}_API_KEY=key[/red]")
        raise typer.Exit(1)

    if provider == "vast":
        p = VastProvider(key)
        instances = p.search(gpu_name=gpu)
        cheap = [i for i in instances if i.price_per_hour <= price_max]
        if not cheap:
            console.print(f"[red]No {gpu} instances below ${price_max}/hr found.[/red]")
            raise typer.Exit(1)

        target = cheap[0]
        console.print(f"[green]Deploying to {target.provider} — {target.num_gpus}x {target.gpu_name} @ ${target.price_per_hour:.3f}/hr (ID: {target.instance_id})[/green]")
        result = p.deploy(target.instance_id, image=image)
        if result.get("success"):
            console.print(f"[green]✅ Deployed successfully![/green]")
        else:
            console.print(f"[red]❌ Deploy failed: {result.get('error')}[/red]")
            raise typer.Exit(1)


@app.command()
def monitor(
    gpu: str = typer.Option("RTX_5090", "--gpu", help="GPU to monitor"),
    price_max: float = typer.Option(0.6, "--price-max", help="Alert if below this price"),
    interval: int = typer.Option(300, "--interval", help="Poll interval in seconds"),
    providers: str = typer.Option("vast", "--providers", help="Providers to monitor"),
    background: bool = typer.Option(False, "--bg", help="Run in background (daemon)"),
):
    """Start monitoring GPU prices with Telegram alerts."""
    import time
    from datetime import datetime

    config = load_config()
    telegram = config.get("alerts", {}).get("telegram", {})
    bot_token = telegram.get("bot_token") or os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = telegram.get("chat_id") or os.getenv("TELEGRAM_CHAT_ID")

    console.print(f"[cyan]🔁 Starting monitor — {gpu} < ${price_max}/hr — every {interval}s[/cyan]")

    while True:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        console.print(f"[{ts}] Checking...", end=" ")

        results = []
        if "vast" in providers:
            key = config.get("providers", {}).get("vast", {}).get("api_key") or os.getenv("VAST_API_KEY")
            if key:
                p = VastProvider(key)
                instances = p.search(gpu_name=gpu)
                results.extend([(i, "vast") for i in instances])

        cheap = [(i, prov) for i, prov in results if i.price_per_hour <= price_max]

        if cheap:
            cheap.sort(key=lambda x: x[0].price_per_hour)
            lines = [f"🚨 <b>{gpu} &lt;${price_max}/hr!</b>\n"]
            for inst, prov in cheap[:5]:
                lines.append(
                    f"• ${inst.price_per_hour:.3f}/hr | {inst.num_gpus}x {inst.gpu_name} | {inst.location}\n"
                    f"  ID:{inst.instance_id} | reli:{inst.reliability:.1%}"
                )
            msg = "\n".join(lines)
            if bot_token and chat_id:
                send_telegram(msg, bot_token, chat_id)
            console.print(f"[green]FOUND! {len(cheap)} instances < ${price_max}/hr — Telegram alert sent![/green]")
        else:
            console.print("[yellow]No cheap instances.[/yellow]")

        time.sleep(interval)


@app.command()
def config_cmd(
    action: str = typer.Option("show", "--action", help="show, set, or clear"),
    key: Optional[str] = typer.Option(None, "--key", help="Config key (e.g. vast.api_key)"),
    value: Optional[str] = typer.Option(None, "--value", help="Value to set"),
):
    """Manage configuration."""
    cfg = load_config()
    if action == "show":
        import yaml
        console.print("[cyan]Current config:[/cyan]")
        console.print(yaml.dump(cfg, default_flow_style=False))
    elif action == "set":
        if not key or not value:
            console.print("[red]Need --key and --value[/red]")
            raise typer.Exit(1)
        save_config({**cfg, key: value})
        console.print(f"[green]Set {key} = {value}[/green]")
    elif action == "clear":
        save_config({})
        console.print("[green]Config cleared.[/green]")


if __name__ == "__main__":
    app()