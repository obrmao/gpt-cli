
import pytest
import gptcli
import sys
from gptcli.gpt import main

def test_version_argument(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["gpt", "-v"])
    monkeypatch.setattr("gptcli.gpt.choose_config_file", lambda x: None)

    with pytest.raises(SystemExit) as e:
        main()

    assert e.type == SystemExit
    assert e.value.code == 0

    captured = capsys.readouterr()
    assert f"gpt-cli v{gptcli.__version__}\n" == captured.out
