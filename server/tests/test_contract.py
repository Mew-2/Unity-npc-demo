from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

import app as app_module
import llm
import offline
import validator
from app import app
from schema import WorldSnapshot

client = TestClient(app)

ANCHOR_IDS = ("door", "bed", "window", "screen", "desk", "lamp", "player")


def _world() -> dict:
    return {
        "anchors": [{"id": anchor_id, "desc": anchor_id} for anchor_id in ANCHOR_IDS],
        "entities": [{"id": "npc", "kind": "npc", "at": "bed"}],
        "light": "on",
        "curtain": "closed",
        "time": "night",
    }


def _snapshot() -> WorldSnapshot:
    return WorldSnapshot.model_validate(_world())


def test_http_contract() -> None:
    schema = app.openapi()
    assert {"/health", "/direct"} <= set(schema["paths"])
    assert "get" in schema["paths"]["/health"]
    assert "post" in schema["paths"]["/direct"]

    health = client.get("/health")
    assert health.status_code == 200
    assert set(health.json()) == {"ok", "offline", "model"}

    request_props = schema["components"]["schemas"]["DirectRequest"]["properties"]
    response_props = schema["components"]["schemas"]["DirectResponse"]["properties"]
    assert {"player_text", "world"} <= set(request_props)
    assert {"say", "commands"} <= set(response_props)


def test_world_snapshot_required_fields() -> None:
    fields = WorldSnapshot.model_fields
    assert set(fields) == {"anchors", "entities", "light", "curtain", "time"}
    for name in ("light", "curtain", "time"):
        assert fields[name].is_required()


def test_validator_contract_tables_are_locked() -> None:
    assert validator.VALID_OPS == {"move", "look_at", "set"}
    assert validator.MAX_COMMANDS == 5
    assert validator.SET_TARGETS == {
        "light": {"on", "off"},
        "curtain": {"open", "closed"},
        "outfit": {"nightgown", "daydress"},
        "npc": {"sit", "lap", "stand", "sing", "sleep"},
        "player": {"lap", "stand", "sleep"},
        "time": {"night", "morning"},
    }


@pytest.mark.parametrize(
    ("target", "states"),
    [
        ("light", {"on", "off"}),
        ("curtain", {"open", "closed"}),
        ("outfit", {"nightgown", "daydress"}),
        ("npc", {"sit", "lap", "stand", "sing", "sleep"}),
        ("player", {"lap", "stand", "sleep"}),
        ("time", {"night", "morning"}),
    ],
)
def test_every_allowed_set_state_is_accepted(target: str, states: set[str]) -> None:
    world = _snapshot()
    for state in sorted(states):
        assert validator.validate_commands([{"op": "set", "target": target, "state": state}], world) == []


@pytest.mark.parametrize(
    ("target", "state"),
    [
        ("light", "dim"),
        ("light", "open"),
        ("curtain", "on"),
        ("outfit", "maid"),
        ("npc", "run"),
        ("npc", "nightgown"),
        ("player", "sit"),
        ("time", "noon"),
        ("unknown", "on"),
    ],
)
def test_invalid_set_state_is_rejected(target: str, state: str) -> None:
    errors = validator.validate_commands([{"op": "set", "target": target, "state": state}], _snapshot())
    assert errors


@pytest.mark.parametrize(
    "command",
    [
        {"op": "move", "entity": "npc", "anchor": "window"},
        {"op": "move", "entity": "npc", "anchor": "player"},
        {"op": "look_at", "entity": "npc", "target": "player"},
        {"op": "look_at", "entity": "npc", "target": "door"},
    ],
)
def test_valid_movement_commands(command: dict) -> None:
    assert validator.validate_commands([command], _snapshot()) == []


@pytest.mark.parametrize(
    "command",
    [
        {"op": "move", "entity": "npc", "anchor": "kitchen"},
        {"op": "move", "entity": "ghost", "anchor": "bed"},
        {"op": "look_at", "entity": "npc", "target": "moon"},
        {"op": "look_at", "entity": "ghost", "target": "player"},
        {"op": "spawn", "anchor": "player"},
        {"op": "dance"},
        {"op": "set", "target": "light"},
    ],
)
def test_invalid_movement_or_unknown_commands(command: dict) -> None:
    assert validator.validate_commands([command], _snapshot())


def test_command_count_limit() -> None:
    command = {"op": "look_at", "entity": "npc", "target": "player"}
    world = _snapshot()
    assert validator.validate_commands([command] * 5, world) == []
    assert validator.validate_commands([command] * 6, world)


@pytest.mark.parametrize("commands", [None, "x", {}, ["not-a-dict"]])
def test_non_list_or_non_dict_commands_are_rejected(commands: object) -> None:
    assert validator.validate_commands(commands, _snapshot())


def test_offline_fixture_contract() -> None:
    lines = offline.load_lines()
    assert lines
    world = WorldSnapshot.model_validate(
        {
            "anchors": [{"id": anchor_id, "desc": anchor_id} for anchor_id in ("door", "bed", "window")],
            "entities": [{"id": "npc", "kind": "npc", "at": "bed"}],
            "light": "on",
            "curtain": "closed",
            "time": "night",
        }
    )
    for item in lines:
        assert isinstance(item, dict)
        assert isinstance(item.get("player_text"), str) and item["player_text"]
        response = item.get("response")
        assert isinstance(response, dict)
        assert isinstance(response.get("say"), str)
        commands = response.get("commands")
        assert isinstance(commands, list)
        assert validator.validate_commands(commands, world) == []
    assert set(offline.FALLBACK) == {"say", "commands"}
    assert offline.FALLBACK["commands"] == []


def test_history_window_keeps_only_last_five_valid_rounds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OFFLINE", raising=False)
    monkeypatch.setattr(llm, "is_configured", lambda: True)
    counter = 0

    async def fake_call(messages: list[dict[str, str]]) -> dict:
        nonlocal counter
        counter += 1
        return {"say": f"s{counter}", "commands": []}

    monkeypatch.setattr(llm, "call_llm", fake_call)
    app_module._history.clear()
    try:
        for index in range(6):
            response = client.post(
                "/direct",
                json={"player_text": f"m{index}", "world": _world()},
            )
            assert response.status_code == 200
            assert response.json()["commands"] == []
        history = list(app_module._history)
        assert len(history) == 10
        assert [message["content"] for message in history if message["role"] == "user"] == [
            f"m{index}" for index in range(1, 6)
        ]
        assert json.loads(history[1]["content"])["commands"] == []
    finally:
        app_module._history.clear()


def test_invalid_turn_is_not_added_to_history(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OFFLINE", raising=False)
    monkeypatch.setattr(llm, "is_configured", lambda: True)

    async def fake_call(messages: list[dict[str, str]]) -> dict:
        return {"say": "x", "commands": [{"op": "dance"}]}

    monkeypatch.setattr(llm, "call_llm", fake_call)
    app_module._history.clear()
    try:
        response = client.post("/direct", json={"player_text": "跳支舞", "world": _world()})
        assert response.status_code == 200
        assert response.json()["commands"] == []
        assert "做不到" in response.json()["say"]
        assert list(app_module._history) == []
    finally:
        app_module._history.clear()
