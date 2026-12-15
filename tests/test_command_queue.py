"""PolicyClient's queue of commands waiting for the running one to finish
(qml/CommandQueue.js, run here under Node)."""

import json
from pathlib import Path

from fakes import run_js

SOURCE = Path(__file__).parents[1] / "qml" / "CommandQueue.js"


def queues(*cases):
    """The queue left after enqueuing each case's commands in order."""
    return run_js(
        SOURCE,
        "return input.map((steps) => steps.reduce((q, args) => context.enqueue(q, args), []));",
        cases,
    )


def test_only_the_last_picked_profile_waits_to_be_applied():
    """Clicking through profiles applied every one of them in turn."""
    (queue,) = queues([["use", "a"], ["use", "b"], ["use", "c"]])

    assert queue == [["use", "c"]]


def test_the_last_toggle_of_automatic_apply_wins():
    (queue,) = queues(
        [
            ["config", "update", '{"automaticApply":false}'],
            ["config", "update", '{"automaticApply":true}'],
        ]
    )

    assert queue == [["config", "update", '{"automaticApply":true}']]


def test_merged_syncs_keep_a_pending_display_change():
    display_first, display_last = queues(
        [["sync", "display"], ["sync"]],
        [["sync"], ["sync", "display"]],
    )

    assert display_first == [["sync", "display"]]
    assert display_last == [["sync", "display"]]


def test_a_status_request_waits_only_when_nothing_else_does():
    """Every reply carries the full status."""
    alone, behind_use, before_use = queues(
        [["status"], ["status"]],
        [["use", "a"], ["status"]],
        [["status"], ["use", "a"]],
    )

    assert alone == [["status"]]
    assert behind_use == [["use", "a"]]
    assert before_use == [["use", "a"]]


def test_different_commands_all_wait_in_order():
    (queue,) = queues([["use", "a"], ["sync"], ["config", "update", "{}"]])

    assert queue == [["use", "a"], ["sync"], ["config", "update", "{}"]]


def config(payload):
    return ["config", "update", json.dumps(payload, separators=(",", ":"))]


def parsed(queue):
    return [json.loads(args[2]) if args[0] == "config" else args for args in queue]


def test_waiting_config_updates_merge_newest_field_wins():
    """A toggle waiting behind a running command must survive a settings edit
    queued after it."""
    toggle_then_edit, two_fields, same_field = queues(
        [config({"automaticApply": False}), config({"pluggedIn": {"refreshTarget": 120}})],
        [
            config({"pluggedIn": {"refreshTarget": 120}}),
            config({"pluggedIn": {"powerProfile": "balanced"}}),
        ],
        [
            config({"onBattery": {"refreshTarget": 90}}),
            config({"onBattery": {"refreshTarget": 60}}),
        ],
    )

    assert parsed(toggle_then_edit) == [
        {"automaticApply": False, "pluggedIn": {"refreshTarget": 120}}
    ]
    assert parsed(two_fields) == [{"pluggedIn": {"refreshTarget": 120, "powerProfile": "balanced"}}]
    assert parsed(same_field) == [{"onBattery": {"refreshTarget": 60}}]


def test_a_merged_update_keeps_a_null_value():
    """null means "Don't change"; it must not be dropped as missing."""
    (queue,) = queues(
        [
            config({"onBattery": {"refreshTarget": 60}}),
            config({"onBattery": {"refreshTarget": None}}),
        ]
    )

    assert parsed(queue) == [{"onBattery": {"refreshTarget": None}}]


def test_a_merged_update_waits_after_other_commands():
    (queue,) = queues(
        [config({"automaticApply": True}), ["use", "a"], config({"automaticApply": False})]
    )

    assert parsed(queue) == [["use", "a"], {"automaticApply": False}]


def test_unparsable_config_update_is_replaced():
    (queue,) = queues([["config", "update", "{nope"], config({"automaticApply": True})])

    assert parsed(queue) == [{"automaticApply": True}]
