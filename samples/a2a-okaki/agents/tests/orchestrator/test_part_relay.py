import pytest
from a2a.types import Artifact

from orchestrator import part_relay
from orchestrator.const import ATTACHMENTS_KEEP_SEC
from orchestrator.part_relay import PartRelay


def test_取り出されなかったものは_時間がたったら捨てる(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 1000.0
    monkeypatch.setattr(part_relay.time, "monotonic", lambda: now)
    relay = PartRelay()
    relay.hold("取り消し", [Artifact(name="old")])

    now += ATTACHMENTS_KEEP_SEC - 1
    relay.hold("処理中", [Artifact(name="new")])
    assert set(relay._artifacts_by_call) == {"取り消し", "処理中"}

    now += 2
    relay.hold("次", [])
    assert set(relay._artifacts_by_call) == {"処理中", "次"}
    assert [item.name for item in relay.take("処理中")] == ["new"]
