import pytest

from saudi_stocks.cli import main


def test_help_works_without_starting_spark(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])
    assert exit_info.value.code == 0
    assert "download" in capsys.readouterr().out


def test_unknown_command_fails():
    with pytest.raises(SystemExit) as exit_info:
        main(["dance"])
    assert exit_info.value.code != 0
