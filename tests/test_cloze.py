import pytest
from unittest.mock import MagicMock, patch
from gptcli.gpt import run_cloze


@pytest.fixture
def mock_assistant():
    return MagicMock()


@patch("gptcli.gpt.simple_response")
@patch("rich.prompt.Prompt.ask")
def test_run_cloze_correct_answer(mock_ask, mock_simple_response, mock_assistant):
    mock_simple_response.return_value = "This is a test|test"
    mock_ask.side_effect = ["test", "n"]
    args = MagicMock()
    args.language = "English"
    run_cloze(args, mock_assistant)
    mock_simple_response.assert_called_once()
    assert mock_ask.call_count == 2


@patch("gptcli.gpt.simple_response")
@patch("rich.prompt.Prompt.ask")
def test_run_cloze_incorrect_answer(mock_ask, mock_simple_response, mock_assistant):
    mock_simple_response.return_value = "This is a test|test"
    mock_ask.side_effect = ["wrong", "n"]
    args = MagicMock()
    args.language = "English"
    run_cloze(args, mock_assistant)
    mock_simple_response.assert_called_once()
    assert mock_ask.call_count == 2