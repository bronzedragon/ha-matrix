"""Install the bundled Lovelace resource without blocking Home Assistant."""
from pathlib import Path
import os
import tempfile

CARD = "matrix-adaptive-preview-card.js"
SOURCE = Path(__file__).parent / "frontend" / CARD

def install_card(config_dir, source=SOURCE):
    """Atomically update only the integration-owned card; leave other files alone."""
    target = Path(config_dir) / "www" / "community" / "matrix-display" / CARD
    data = Path(source).read_bytes()
    if not data:
        raise ValueError("Bundled preview card is empty")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file() and target.read_bytes() == data:
        return False
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".matrix-card-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
        os.chmod(temporary, 0o644)
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return True
