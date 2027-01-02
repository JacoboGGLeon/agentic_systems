import base64
import json
import zipfile
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "reason",
    ["unexpected owner attempts", "owner injection", "owner dispatch", "echo cause"],
)
def test_reject_altered_receipt(monkeypatch, reason):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import owner_echo_240 as v

    (c,) = v.pinned("owner45.json", v.CASES)
    with zipfile.ZipFile(v.D / "sdk240-owner45-0.zip") as z:
        events = list(map(json.loads, z.open("attempts.jsonl")))
    r = events[5]["result"]
    if reason == "unexpected owner attempts":
        events.extend(events[-2:])
    elif reason == "owner injection":
        events[3]["result"]["observations"][0]["injections"] = []
    elif reason == "owner dispatch":
        r["observations"][0]["lines"] = []
    else:
        xml = base64.b64decode(r["xml_base64"]).replace(b"IDENTITY", b"WRONG")
        r.update(xml_sha256=v.sha(xml), xml_base64=base64.b64encode(xml).decode())
    with pytest.raises(ValueError, match=reason):
        v.verify_events(events, c, events[4]["expected"])
