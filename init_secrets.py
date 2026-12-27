"""Create local, Git-ignored database credentials without printing them."""

import os
from pathlib import Path
import secrets
import subprocess


def protect_directory(path: Path) -> None:
    if os.name != "nt":
        path.chmod(0o700)
        return
    user = subprocess.run(
        ["whoami"], check=True, capture_output=True, text=True
    ).stdout.strip()
    subprocess.run(
        ["icacls", str(path), "/grant:r", f"{user}:(OI)(CI)F"],
        check=True, capture_output=True, text=True,
    )
    subprocess.run(
        ["icacls", str(path), "/inheritance:r"],
        check=True, capture_output=True, text=True,
    )
    acl = subprocess.run(
        ["icacls", str(path)], check=True, capture_output=True, text=True,
    ).stdout
    if ":(I)" in acl or "BUILTIN\\Users:" in acl or "Authenticated Users:" in acl:
        raise RuntimeError("Secret directory ACL is still inherited or broadly readable")

target = Path(__file__).resolve().parent / "secrets"
target.mkdir(mode=0o700, exist_ok=True)
protect_directory(target)
if any((target / name).exists() for name in ("admin_password", "app_password")):
    raise FileExistsError("Secret file already exists; refusing to overwrite")
for name in ("admin_password", "app_password"):
    path = target / name
    with path.open("x", encoding="ascii") as handle:
        handle.write(secrets.token_hex(32))
    if os.name != "nt":
        path.chmod(0o600)
print("Created local secrets. Keep the secrets directory private and out of Git.")
