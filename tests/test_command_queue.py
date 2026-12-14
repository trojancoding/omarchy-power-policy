"""PolicyClient's queue of commands waiting for the running one to finish
(qml/CommandQueue.js, run here under Node)."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SOURCE = Path(__file__).parents[1] / "qml" / "CommandQueue.js"

HARNESS = r"""
const vm = require("node:vm");
const fs = require("node:fs");
const [source, cases] = process.argv.slice(-2);
// `.pragma library` is a QML directive, not JavaScript.
const code = fs.readFileSync(source, "utf8").replace(/^\.pragma .*$/m, "");
const context = {};
vm.runInNewContext(code, context);
const results = JSON.parse(cases).map((steps) =>
  steps.reduce((queue, args) => context.enqueue(queue, args), []));
console.log(JSON.stringify(results));
"""


def queues(*cases):
    """The queue left after enqueuing each case's commands in order."""
    node = shutil.which("node")
    if node is None:
        if os.environ.get("CI"):
            pytest.fail("CI must run the queue tests; node is missing")
        pytest.skip("node is not installed")
    output = subprocess.run(
        [node, "-e", HARNESS, str(SOURCE), json.dumps(cases)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(output)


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
