"""Argument routing, replies and exit codes."""

import json

import pytest

from omarchy_power_policy import cli


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["override", "clear"],
        ["use"],
        ["use", "a", "b"],
        ["sync", "now"],
        ["config", "update"],
        ["config", "replace", "{}"],
    ],
)
def test_a_malformed_command_is_refused_with_a_message(session, argv):
    code, reply = session.run(*argv)

    assert code == 2
    assert reply["message"]


def test_a_bug_inside_a_command_is_not_reported_as_a_usage_error(session, monkeypatch):
    """Catching TypeError to detect a wrong argument count also swallowed
    real bugs as 'exit 2'."""

    def broken(ctx):
        raise TypeError("a real bug")

    monkeypatch.setitem(cli.COMMANDS, "status", cli.Command(broken, 0, 0))

    with pytest.raises(TypeError, match="a real bug"):
        session.run("status")


def test_main_prints_one_json_object_and_returns_the_exit_code(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["omarchy-power-policy", "nope"])

    assert cli.main() == 2
    assert "message" in json.loads(capsys.readouterr().out)
