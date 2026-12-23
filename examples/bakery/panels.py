"""Open both read-only dashboards for the reader."""

from contextlib import contextmanager
import socket
from urllib.request import urlopen

import agentic_wallet as walletkit


@contextmanager
def monitors(root, *, destination=None):
    panels = {}
    try:
        for role in ("personal", "business"):
            options = (
                destination(role)
                if destination
                else {"path": str((root / role).resolve())}
            )
            reader = walletkit.open(**options)
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
            panel = reader.monitor(port=port)
            panels[role] = panel
            with urlopen(
                panel.local_url.rstrip("/") + "/_stcore/health", timeout=5
            ) as response:
                if response.status != 200 or response.read().strip() != b"ok":
                    raise RuntimeError(role)
        yield panels
    finally:
        for panel in panels.values():
            panel.stop()
