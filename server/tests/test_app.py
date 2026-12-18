import json
import os

os.environ["OFFLINE"] = "1"

from fastapi.testclient import TestClient

import app as app_module
import llm
import prompt
from app import app
from schema import AnchorInfo, DirectRequest, EntityInfo, WorldSnapshot

client = TestClient(app)

WORLD = {
    "anchors": [
        {"id": "door", "desc": "门口"},
        {"id": "bed", "desc": "床边"},
        {"id": "window", "desc": "窗边"},
        {"id": "screen", "desc": "屏风"},
        {"id": "desk", "desc": "梳妆台"},
        {"id": "lamp", "desc": "台灯"},
        {"id": "player", "desc": "你"},
    ],
    "entities": [{"id": "npc", "kind": "npc", "at": "bed"}],
    "light": "on",
    "curtain": "closed",
    "time": "night",
}


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["offline"] is True


def test_offline_valid_turn():
    response = client.post(
        "/direct",
        json={"player_text": "关灯，然后到床边看着我", "world": WORLD},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["say"]
    assert body["commands"]


def test_offline_sleep_request():
    response = client.post("/direct", json={"player_text": "陪我睡", "world": WORLD})
    assert response.status_code == 200
    assert response.json()["commands"] == [{"op": "set", "target": "npc", "state": "sleep"}]


def test_good_night_is_dialogue_not_sleep_trigger():
    response = client.post("/direct", json={"player_text": "晚安", "world": WORLD})
    assert response.status_code == 200
    assert response.json()["commands"] == []


def test_offline_morning():
    response = client.post("/direct", json={"player_text": "天亮了", "world": WORLD})
    assert response.status_code == 200
    assert response.json()["commands"] == [{"op": "set", "target": "time", "state": "morning"}]


def test_offline_sing_is_supported():
    response = client.post("/direct", json={"player_text": "唱首歌", "world": WORLD})
    assert response.status_code == 200
    assert response.json()["commands"] == [{"op": "set", "target": "npc", "state": "sing"}]


def test_offline_dance_is_rejected():
    response = client.post("/direct", json={"player_text": "跳支舞", "world": WORLD})
    assert response.status_code == 200
    assert response.json()["commands"] == []


def test_invalid_commands_are_dropped():
    world = {
        "anchors": [{"id": "door", "desc": "门口"}],
        "entities": [{"id": "npc", "kind": "npc", "at": "door"}],
        "light": "on",
        "curtain": "closed",
        "time": "night",
    }
    response = client.post(
        "/direct",
        json={"player_text": "关灯，然后到床边看着我", "world": world},
    )
    body = response.json()
    assert body["commands"] == []
    assert "做不到" in body["say"]


def test_world_state_is_required():
    world = {"anchors": WORLD["anchors"], "entities": WORLD["entities"]}
    response = client.post("/direct", json={"player_text": "灯留着", "world": world})
    assert response.status_code == 422


def test_world_state_rejects_invalid_enum():
    for field, value in (("light", "dim"), ("curtain", "half"), ("time", "noon")):
        world = {**WORLD, field: value}
        response = client.post("/direct", json={"player_text": "灯留着", "world": world})
        assert response.status_code == 422


def test_prompt_includes_world_state_without_hold_rule():
    world = WorldSnapshot(
        anchors=[AnchorInfo(id="bed"), AnchorInfo(id="player")],
        entities=[EntityInfo(id="npc", kind="npc", at="bed")],
        light="off",
        curtain="open",
        time="morning",
    )
    messages = prompt.build_messages(DirectRequest(player_text="灯留着", world=world), [])
    system = messages[0]["content"]
    assert "light: off" in system
    assert "curtain: open" in system
    assert "time: morning" in system
    assert "留着／别动／不用关" not in system
    assert "不得生成改变该状态的 set 指令" not in system
    assert "台词也必须与当前世界状态一致" not in system


def test_live_history_and_prompt_carry_state_and_commands(monkeypatch):
    monkeypatch.delenv("OFFLINE", raising=False)
    monkeypatch.setattr(llm, "is_configured", lambda: True)
    captured = []

    async def fake_call(messages):
        captured.append(messages)
        if len(captured) == 1:
            return {
                "say": "好，我关灯了。",
                "commands": [{"op": "set", "target": "light", "state": "off"}],
            }
        return {"say": "好，灯留着。", "commands": []}

    monkeypatch.setattr(llm, "call_llm", fake_call)
    app_module._history.clear()
    try:
        first = client.post(
            "/direct",
            json={"player_text": "关灯", "world": {**WORLD, "light": "on"}},
        )
        assert first.status_code == 200
        assert first.json()["commands"] == [
            {"op": "set", "target": "light", "state": "off"}
        ]
        second = client.post(
            "/direct",
            json={"player_text": "灯留着", "world": {**WORLD, "light": "off"}},
        )
        assert second.status_code == 200
        assert len(captured) == 2
        assert "light: on" in captured[0][0]["content"]
        assert "留着／别动／不用关" not in captured[0][0]["content"]
        assert "light: off" in captured[1][0]["content"]
        assistant_history = [m for m in captured[1] if m["role"] == "assistant"]
        assert assistant_history
        stored = json.loads(assistant_history[-1]["content"])
        assert stored["say"] == "好，我关灯了。"
        assert stored["commands"] == [{"op": "set", "target": "light", "state": "off"}]
    finally:
        app_module._history.clear()
