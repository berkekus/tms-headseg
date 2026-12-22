"""Sign one reviewed release installer. Keep the private key on the release computer."""
import argparse
from base64 import b64encode
from hashlib import file_digest
from pathlib import Path
import re

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

PUBLIC = Path(__file__).resolve().parents[2] / "tools/mri_prototype/assets/update-key.pub"
PRIVATE = Path.home() / ".config/mri-workbench-release/signing.key"


def sign(path):
    if not re.fullmatch(r"Workbench-E5-[0-9]+\.[0-9]+\.[0-9]+-(arm64\.dmg|x64\.exe)", path.name):
        raise ValueError("Expected a versioned Workbench installer")
    key = Ed25519PrivateKey.from_private_bytes(PRIVATE.read_bytes())
    if b64encode(key.public_key().public_bytes_raw()).decode() != PUBLIC.read_text().strip():
        raise ValueError("Release key does not match the installed public key")
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    signature = key.sign(f"{path.name} {digest}".encode("ascii"))
    return f"<!-- workbench-signature {path.name} {b64encode(signature).decode()} -->"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("installer", type=Path)
    print(sign(parser.parse_args().installer))
