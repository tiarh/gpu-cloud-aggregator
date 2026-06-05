"""SSH config helper."""
import os


def generate_ssh_config(instances: list) -> str:
    """Generate SSH config entries from instance list."""
    lines = ["# GPU Cloud Aggregator — managed SSH config\n"]
    for inst in instances:
        ssh = inst.get("ssh", {})
        if isinstance(ssh, dict) and ssh.get("host"):
            lines.append(f"Host {inst['provider']}-{inst['instance_id']}\n")
            lines.append(f"  HostName {ssh['host']}\n")
            lines.append(f"  Port {ssh.get('port', 22)}\n")
            lines.append(f"  User root\n")
            lines.append(f"  # {inst.get('gpu_name')} | ${inst.get('price_per_hour')}/hr\n\n")
    return "".join(lines)


def write_ssh_config(content: str, path: str):
    """Append SSH config to file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as f:
        f.write(content)


def get_ssh_command(instance: dict) -> str:
    """Return SSH command string for an instance."""
    ssh = instance.get("ssh", {})
    if isinstance(ssh, dict) and ssh.get("host"):
        return f"ssh root@{ssh['host']} -p {ssh.get('port', 22)}"
    return ""