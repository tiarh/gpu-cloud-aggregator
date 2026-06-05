"""GPU Cloud Aggregator CLI — Typer + Rich."""
import os, sys, time, json
import typer
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import print as rprint
from datetime import datetime
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from providers.vast import VastProvider
from providers.runpod import RunPodProvider
from providers.lambda_labs import LambdaProvider
from providers.quickpod import QuickPodProvider
from utils.config import load_config, save_config, get_provider_key
from utils.alerts import send_telegram, send_alert
from utils.ssh import generate_ssh_config, write_ssh_config

app = typer.Typer(help="🖥️ GPU Cloud Aggregator CLI — Compare & deploy GPU instances")
console = Console()


# ── Provider registry ──────────────────────────────────────────────
PROVIDERS = {
    "vast":     VastProvider,
    "runpod":   RunPodProvider,
    "lambda":   LambdaProvider,
    "quickpod": QuickPodProvider,
    # "helium":   HeliumProvider,  # TODO: add when API discovered
}


# ── Shared result fetcher ──────────────────────────────────────────
def fetch_all(gpu: Optional[str], providers_list, config: dict) -> list:
    results = []
    for pname in providers_list:
        key = get_provider_key(pname)
        if not key:
            continue
        prov_cls = PROVIDERS.get(pname)
        if not prov_cls:
            continue
        try:
            insts = prov_cls(key).search(gpu_name=gpu)
            for i in insts:
                i._provider_name = pname
            results.extend(insts)
        except Exception as e:
            console.print(f"[yellow]⚠ {pname}: {e}[/yellow]")
    return results


# ── COMMANDS ───────────────────────────────────────────────────────

@app.command()
def compare(
    gpu:        Optional[str] = typer.Option(None, "--gpu", help="GPU name filter (e.g. RTX_5090, A100, H100)"),
    price_max:  float = typer.Option(999.0, "--price-max", help="Max price $/hr"),
    location:   Optional[str] = typer.Option(None, "--location", help="Filter by location substring"),
    sort_by:    str = typer.Option("price", "--sort", help="Sort: price | reliability | inet_down"),
    limit:      int = typer.Option(30, "--limit", help="Max rows"),
    providers:  str = typer.Option("vast", "--providers", help="Comma-separated: vast,runpod,lambda"),
):
    """Compare GPU prices across all providers."""
    config = load_config()
    providers_list = [p.strip() for p in providers.split(",")]

    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console):
        results = fetch_all(gpu, providers_list, config)

    sort_map = {
        "price":       lambda x: x.price_per_hour,
        "reliability": lambda x: x.reliability,
        "inet_down":   lambda x: x.inet_down,
    }
    results.sort(key=sort_map.get(sort_by, lambda x: x.price_per_hour))

    if price_max < 999:
        results = [r for r in results if r.price_per_hour <= price_max]
    if location:
        results = [r for r in results if location.lower() in r.location.lower()]

    results = results[:limit]

    table = Table(title=f"GPU Prices — {gpu or 'ALL'} (max ${price_max}/hr)")
    table.add_column("Price", style="green bold", justify="right")
    table.add_column("GPU", style="cyan")
    table.add_column("Count", justify="center")
    table.add_column("Provider", style="magenta")
    table.add_column("Location", style="yellow")
    table.add_column("Reliability", justify="center")
    table.add_column("Down/Up (Mbps)", justify="right")
    table.add_column("ID / Instance", style="dim")

    for inst in results:
        table.add_row(
            f"${inst.price_per_hour:.3f}/hr",
            inst.gpu_name,
            f"x{inst.num_gpus}",
            inst.provider,
            inst.location,
            f"{inst.reliability:.1%}",
            f"{inst.inet_down}/{inst.inet_up}",
            inst.instance_id,
        )

    console.print(table)
    console.print(f"[dim]{len(results)} instance(s) shown[/dim]")


@app.command()
def list(
    gpu:     Optional[str] = typer.Option(None, "--gpu", help="Filter GPU type"),
    providers: str = typer.Option("vast", "--providers", help="Providers"),
):
    """List all available GPU instances (short output)."""
    config = load_config()
    providers_list = [p.strip() for p in providers.split(",")]
    results = fetch_all(gpu, providers_list, config)

    for inst in sorted(results, key=lambda x: x.price_per_hour):
        status = "🟢" if inst.rentable else "🔴"
        console.print(f"{status} {inst.provider:8} | {inst.num_gpus}x {inst.gpu_name:15} | "
                      f"${inst.price_per_hour:.3f}/hr | {inst.location} | ID:{inst.instance_id}")


@app.command()
def deploy(
    gpu:       str = typer.Option(..., "--gpu", help="GPU name (required)"),
    price_max: float = typer.Option(0.6, "--price-max", help="Max price $/hr"),
    image:     str = typer.Option("pytorch/pytorch", "--image", help="Docker image"),
    provider:  str = typer.Option("vast", "--provider", help="Provider: vast | runpod | lambda"),
    api_key:   Optional[str] = typer.Option(None, "--api-key", help="Override API key"),
    dry_run:   bool = typer.Option(False, "--dry-run", help="Show target without deploying"),
):
    """Deploy to cheapest available instance below price threshold."""
    config = load_config()
    key = api_key or get_provider_key(provider)

    if not key:
        console.print(f"[red]❌ No API key for {provider}. Set via: gpu config --set {provider.upper()}_API_KEY=***[/red]")
        raise typer.Exit(1)

    prov_cls = PROVIDERS.get(provider)
    if not prov_cls:
        console.print(f"[red]❌ Unknown provider: {provider}[/red]")
        raise typer.Exit(1)

    console.print(f"[cyan]🔍 Searching {provider} for {gpu} < ${price_max}/hr...[/cyan]")
    instances = prov_cls(key).search(gpu_name=gpu)
    cheap = [i for i in instances if i.price_per_hour <= price_max]

    if not cheap:
        console.print(f"[red]❌ No {gpu} instances below ${price_max}/hr found.[/red]")
        raise typer.Exit(1)

    target = cheap[0]
    console.print(f"""
[green]🎯 Target found:
  Provider : {provider}
  GPU      : {target.num_gpus}x {target.gpu_name}
  Price    : ${target.price_per_hour:.3f}/hr
  Location : {target.location}
  Instance : {target.instance_id}
  Image    : {image}
[/green]""")

    if dry_run:
        console.print("[yellow]Dry-run mode — no deployment.[/yellow]")
        raise typer.Exit(0)

    console.print("[cyan]⏳ Deploying...[/cyan]")
    result = target.raw  # fallback
    try:
        result = prov_cls(key).deploy(target.instance_id, image=image)
    except Exception as e:
        result = {"error": str(e)}

    if result.get("success") or result.get("id"):
        console.print(f"[green]✅ Deployed! Instance: {result.get('id') or result.get('instance_id')}[/green]")
        if provider == "vast":
            console.print(f"[dim]SSH will be available once instance starts.[/dim]")
    else:
        console.print(f"[red]❌ Deploy failed: {result.get('error', result)}[/red]")
        raise typer.Exit(1)


@app.command()
def monitor(
    gpu:        str = typer.Option("RTX_5090", "--gpu", help="GPU to monitor"),
    price_max:  float = typer.Option(0.6, "--price-max", help="Alert if below this price"),
    interval:   int = typer.Option(300, "--interval", help="Poll interval (seconds)"),
    providers:  str = typer.Option("vast", "--providers", help="Providers to check"),
    background: bool = typer.Option(False, "--bg", help="Daemon mode (no TTY)"),
):
    """Poll GPU prices and send Telegram alerts when cheap instances appear."""
    config = load_config()
    telegram = config.get("alerts", {}).get("telegram", {})
    bot_token  = telegram.get("bot_token")  or os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id    = telegram.get("chat_id")    or os.getenv("TELEGRAM_CHAT_ID")
    providers_list = [p.strip() for p in providers.split(",")]

    console.print(f"[cyan]🔁 Monitor started — {gpu} < ${price_max}/hr — every {interval}s[/cyan]")
    if bot_token and chat_id:
        console.print("[dim]📲 Telegram alerts ON[/dim]")
    else:
        console.print("[yellow]⚠ Telegram alerts OFF (set TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID)[/yellow]")

    sent_any = False

    while True:
        ts = datetime.now().strftime("%H:%M:%S")
        results = fetch_all(gpu, providers_list, config)
        cheap = [r for r in results if r.price_per_hour <= price_max]

        if cheap:
            cheap.sort(key=lambda x: x.price_per_hour)
            lines = [f"🚨 <b>{gpu} &lt;${price_max}/hr!</b>\n"]
            for inst in cheap[:5]:
                lines.append(
                    f"• ${inst.price_per_hour:.3f}/hr | {inst.num_gpus}x {inst.gpu_name} | {inst.location}\n"
                    f"  {inst.provider} ID:{inst.instance_id} | reli:{inst.reliability:.1%}"
                )
            msg = "\n".join(lines)

            if bot_token and chat_id:
                ok = send_telegram(msg, bot_token, chat_id)
                status = "✅ sent" if ok else "❌ failed"
            else:
                status = "skipped (no telegram)"

            console.print(f"[{ts}] [green]🚨 FOUND {len(cheap)}x < ${price_max}/hr! Telegram: {status}[/green]")
            sent_any = True
        else:
            best = min(results, key=lambda x: x.price_per_hour) if results else None
            best_str = f" (best: ${best.price_per_hour:.3f}/hr {best.gpu_name})" if best else ""
            console.print(f"[{ts}] [dim]No cheap instances{best_str}[/dim]")

        time.sleep(interval)


@app.command()
def status(
    provider: Optional[str] = typer.Option(None, "--provider", "-p", help="Show only this provider"),
):
    """Show current running instances (Vast.ai only for now)."""
    config = load_config()

    if not provider or provider == "vast":
        key = get_provider_key("vast")
        if key:
            try:
                r = requests.get("https://vast.ai/api/v0/instances", headers={"Authorization": f"Bearer {key}"}, timeout=10)
                instances = r.json().get("instances", [])
                if not instances:
                    console.print("[dim]No active Vast.ai instances.[/dim]")
                else:
                    table = Table(title="Vast.ai Active Instances")
                    table.add_column("ID")
                    table.add_column("GPU")
                    table.add_column("Status")
                    table.add_column("Price/hr")
                    table.add_column("SSH")
                    for i in instances:
                        table.add_row(
                            str(i.get("id","")),
                            f"{i.get('num_gpus',0)}x {i.get('gpu_name','')}",
                            i.get("status",""),
                            f"${i.get('dph_total',0):.3f}",
                            i.get("ssh", {}).get("host", "") if isinstance(i.get("ssh"), dict) else str(i.get("ssh","")),
                        )
                    console.print(table)
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")
        else:
            console.print("[yellow]No Vast.ai API key.[/yellow]")


@app.command()
def ssh_config(
    provider: str = typer.Option("vast", "--provider", help="Provider"),
    output:   str = typer.Option("~/.ssh/config", "--output", help="Output path"),
):
    """Generate SSH config for active instances."""
    config = load_config()
    key = get_provider_key(provider)
    if not key:
        console.print("[red]No API key.[/red]")
        raise typer.Exit(1)

    lines = ["# GPU Cloud Aggregator — managed SSH config\n"]
    
    if provider == "vast":
        try:
            r = requests.get("https://vast.ai/api/v0/instances", headers={"Authorization": f"Bearer {key}"}, timeout=10)
            instances = r.json().get("instances", [])
            for inst in instances:
                ssh = inst.get("ssh", {})
                if isinstance(ssh, dict):
                    host = ssh.get("host", "")
                    port = ssh.get("port", 22)
                    if host:
                        lines.append(f"Host vast-{inst.get('id')}\n")
                        lines.append(f"  HostName {host}\n")
                        lines.append(f"  Port {port}\n")
                        lines.append(f"  User root\n")
                        lines.append(f"  # {inst.get('gpu_name')} | ${inst.get('dph_total')}/hr\n\n")
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")
            raise typer.Exit(1)

    out_path = os.path.expanduser(output)
    write_ssh_config("\n".join(lines), out_path)
    console.print(f"[green]✅ SSH config written to {out_path}[/green]")


@app.command()
def config_cmd(
    action: str = typer.Option("show", "--action", "-a", help="show | set | clear"),
    key:    Optional[str] = typer.Option(None, "--key", help="Key to set (e.g. vast.api_key)"),
    value:  Optional[str] = typer.Option(None, "--value", help="Value"),
):
    """Show / set / clear configuration."""
    cfg = load_config()

    if action == "show":
        import yaml
        if cfg:
            console.print(yaml.dump(cfg, default_flow_style=False))
        else:
            console.print("[dim]No config yet. Use: config set --key providers.vast.api_key --value YOUR_KEY[/dim]")

    elif action == "set":
        if not key or not value:
            console.print("[red]Need --key and --value[/red]")
            raise typer.Exit(1)
        # Support dot notation: "providers.vast.api_key"
        parts = key.split(".")
        d = cfg
        for p in parts[:-1]:
            d = d.setdefault(p, {})
        d[parts[-1]] = value
        save_config(cfg)
        console.print(f"[green]✅ {key} = {value}[/green]")

    elif action == "clear":
        save_config({})
        console.print("[green]Config cleared.[/green]")


if __name__ == "__main__":
    app()