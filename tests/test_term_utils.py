from gptcli.cli import parse_args, StreamingMarkdownPrinter, CLIUserInputProvider
import io
import unittest
from unittest.mock import patch, Mock
from rich.console import Console


def test_parse_args():
    assert parse_args("foo") == ("foo", {})
    assert parse_args("foo bar") == ("foo bar", {})
    assert parse_args("this is a prompt --bar 1.0") == (
        "this is a prompt",
        {"bar": "1.0"},
    )
    assert parse_args("this is a prompt --bar 1.0 --baz    2.0") == (
        "this is a prompt",
        {"bar": "1.0", "baz": "2.0"},
    )


class TestStreamingMarkdownPrinterPagination(unittest.TestCase):
    def setUp(self):
        self.output_buffer = io.StringIO()
        self.mock_console = Console(file=self.output_buffer, width=80) # Rich console
        # Mock CLIUserInputProvider, specifically its request_pagination_input method
        self.mock_user_input_provider = Mock(spec=CLIUserInputProvider)
        # Mock shutil.get_terminal_size
        self.mock_terminal_size = Mock(columns=80, lines=10)

    @patch('shutil.get_terminal_size')
    def test_pagination_triggered_for_long_output(self, mock_get_terminal_size):
        mock_get_terminal_size.return_value = self.mock_terminal_size

        # Configure the mock provider to simulate pressing Enter/Space initially
        self.mock_user_input_provider.request_pagination_input.return_value = "continue"

        printer = StreamingMarkdownPrinter(
            console=self.mock_console,
            markdown=False, # Easier to test with plain text output
            user_input_provider=self.mock_user_input_provider
        )

        with printer:
            for i in range(15): # More lines than terminal_height (10)
                printer.print(f"Line {i}\n")

        # Check if pagination was requested
        self.mock_user_input_provider.request_pagination_input.assert_called()

        # Check output - this part is tricky as Rich might add its own newlines.
        # For now, let's focus on the call to request_pagination_input.
        # We expect one call after the first 9 lines (since printing starts at line 0,
        # line 9 is the 10th line printed, triggering pagination when the next line with \n is printed).
        # Or more precisely, when current_lines (0-indexed) reaches terminal_height.
        # If height is 10, lines 0-9 are printed. When line 10 (which is the 11th line) is about to be fully processed,
        # current_lines would be 10 due to its \n.
        # So, after 10 lines with \n, (Line 0 to Line 9), current_lines becomes 10. Pagination is triggered.

        # For 15 lines, and terminal height 10:
        # - After Line 9 is printed (10 lines total), current_lines = 10. _pause_and_prompt is called.
        # - User presses continue. current_lines resets.
        # - Remaining 5 lines (Line 10 to Line 14) are printed. These are less than 10. No further pause.
        self.assertEqual(self.mock_user_input_provider.request_pagination_input.call_count, 1)

        # Verify captured output contains the pause message (or part of it)
        # The actual prompt for pagination is now inside CLIUserInputProvider.request_pagination_input
        # So, StreamingMarkdownPrinter itself doesn't print it directly.
        # Instead, we verify that request_pagination_input was called.
        # The print() inside request_pagination_input will go to stdout, not the Rich console buffer here.
        # To test that prompt, we'd need to patch 'builtins.print' or 'sys.stdout'
        # during the call to request_pagination_input.
        # For this test, assert_called is the main check for StreamingMarkdownPrinter's behavior.

    @patch('shutil.get_terminal_size')
    def test_pagination_continue_with_spacebar(self, mock_get_terminal_size):
        mock_get_terminal_size.return_value = self.mock_terminal_size # height = 10
        self.mock_user_input_provider.request_pagination_input.return_value = "continue"

        printer = StreamingMarkdownPrinter(
            console=self.mock_console,
            markdown=False,
            user_input_provider=self.mock_user_input_provider
        )

        with printer:
            for i in range(25): # Should trigger pagination twice (after line 9, after line 19)
                printer.print(f"Line {i}\n")

        self.assertEqual(self.mock_user_input_provider.request_pagination_input.call_count, 2)

    @patch('shutil.get_terminal_size')
    def test_pagination_quit_with_q(self, mock_get_terminal_size):
        mock_get_terminal_size.return_value = self.mock_terminal_size # height = 10
        self.mock_user_input_provider.request_pagination_input.return_value = "quit"

        printer = StreamingMarkdownPrinter(
            console=self.mock_console,
            markdown=False,
            user_input_provider=self.mock_user_input_provider
        )

        with printer:
            for i in range(25): # Enough lines to trigger multiple times
                printer.print(f"Line {i}\n")
                # After 'quit', the terminal_height should be inf, preventing further calls
                if self.mock_user_input_provider.request_pagination_input.call_count == 1:
                    # Check this condition right after the first potential call
                    # This means we need to check printer.terminal_height state.
                    # However, the change to terminal_height happens *inside* _pause_and_prompt,
                    # which is called by printer.print.
                    pass # Check assertions after the loop

        # request_pagination_input should only be called once
        self.assertEqual(self.mock_user_input_provider.request_pagination_input.call_count, 1)
        # After 'quit', printer's terminal_height should be infinity
        self.assertEqual(printer.terminal_height, float('inf'))

    assert parse_args("this is a prompt --bar=1.0 --baz=2.0") == (
        "this is a prompt",
        {"bar": "1.0", "baz": "2.0"},
    )
