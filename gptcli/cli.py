import re
import shutil
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from openai import OpenAIError, BadRequestError
from prompt_toolkit.key_binding import KeyBindings, KeyPressEvent
from prompt_toolkit.key_binding.bindings import named_commands
from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from typing import Any, Dict, Optional, Tuple

from rich.text import Text
from gptcli.session import (
    ALL_COMMANDS,
    COMMAND_CLEAR,
    COMMAND_QUIT,
    COMMAND_RERUN,
    ChatListener,
    InvalidArgumentError,
    ResponseStreamer,
    UserInputProvider,
)


TERMINAL_WELCOME = """
Hi! I'm here to help. Type `:q` or Ctrl-D to exit, `:c` or Ctrl-C and Enter to clear
the conversation, `:r` or Ctrl-R to re-generate the last response.
To enter multi-line mode, enter a backslash `\\` followed by a new line.
Exit the multi-line mode by pressing ESC and then Enter (Meta+Enter).
Try `:?` for help.
"""


class StreamingMarkdownPrinter:
    def __init__(self, console: Console, markdown: bool, user_input_provider: "CLIUserInputProvider"):
        self.console = console
        self.current_text = ""
        self.markdown = markdown
        self.live: Optional[Live] = None
        self.current_lines = 0
        self.terminal_height = shutil.get_terminal_size().lines
        self.user_input_provider = user_input_provider

    def __enter__(self) -> "StreamingMarkdownPrinter":
        if self.markdown:
            self.live = Live(
                console=self.console, auto_refresh=False, vertical_overflow="visible"
            )
            self.live.__enter__()
        return self

    def print(self, text: str):
        self.current_text += text
        if self.markdown:
            assert self.live
            content = Markdown(self.current_text, style="green")
            self.live.update(content)
            self.live.refresh()
        else:
            self.console.print(Text(text, style="green"), end="")

        self.current_lines += text.count("\n")
        if self.current_lines >= self.terminal_height:
            self._pause_and_prompt()

    def _pause_and_prompt(self):
        action = self.user_input_provider.request_pagination_input()
        if action == "quit":
            # Signal to stop printing further. This needs a proper mechanism.
            # For now, we can set terminal_height to a very large number to prevent further pauses.
            self.terminal_height = float('inf')
        self.current_lines = 0
        # Potentially refresh terminal height if user action is not quit
        if action != "quit":
            self.terminal_height = shutil.get_terminal_size().lines


    def __exit__(self, *args):
        if self.markdown:
            assert self.live
            self.live.__exit__(*args)
        self.console.print()


class CLIResponseStreamer(ResponseStreamer):
    def __init__(self, console: Console, markdown: bool, user_input_provider: "CLIUserInputProvider"):
        self.console = console
        self.markdown = markdown
        self.printer = StreamingMarkdownPrinter(self.console, self.markdown, user_input_provider)
        self.first_token = True

    def __enter__(self):
        self.printer.__enter__()
        return self

    def on_next_token(self, token: str):
        if self.first_token and token.startswith(" "):
            token = token[1:]
        self.first_token = False
        self.printer.print(token)

    def __exit__(self, *args):
        self.printer.__exit__(*args)


class CLIChatListener(ChatListener):
    def __init__(self, markdown: bool, user_input_provider: "CLIUserInputProvider"):
        self.markdown = markdown
        self.console = Console()
        self.user_input_provider = user_input_provider

    def on_chat_start(self):
        console = Console(width=80)
        console.print(Markdown(TERMINAL_WELCOME))

    def on_chat_clear(self):
        self.console.print("[bold]Cleared the conversation.[/bold]")

    def on_chat_rerun(self, success: bool):
        if success:
            self.console.print("[bold]Re-running the last message.[/bold]")
        else:
            self.console.print("[bold]Nothing to re-run.[/bold]")

    def on_error(self, e: Exception):
        if isinstance(e, BadRequestError):
            self.console.print(
                f"[red]Request Error. The last prompt was not saved: {type(e)}: {e}[/red]"
            )
        elif isinstance(e, OpenAIError):
            self.console.print(
                f"[red]API Error. Type `r` or Ctrl-R to try again: {type(e)}: {e}[/red]"
            )
        elif isinstance(e, InvalidArgumentError):
            self.console.print(f"[red]{e.message}[/red]")
        else:
            self.console.print(f"[red]Error: {type(e)}: {e}[/red]")

    def response_streamer(self) -> ResponseStreamer:
        return CLIResponseStreamer(self.console, self.markdown, self.user_input_provider)


def parse_args(input: str) -> Tuple[str, Dict[str, Any]]:
    args = {}
    regex = r"--(\w+)(?:\s+|=)([^\s]+)"
    matches = re.findall(regex, input)
    if matches:
        args = dict(matches)
        input = input.split("--")[0].strip()

    return input, args


class CLIFileHistory(FileHistory):
    def append_string(self, string: str) -> None:
        if string in ALL_COMMANDS:
            return
        return super().append_string(string)


class CLIUserInputProvider(UserInputProvider):
    def __init__(self, history_filename) -> None:
        self.prompt_session = PromptSession[str](
            history=CLIFileHistory(history_filename)
        )
        self.pagination_active = False # Added for pagination mode

    def get_user_input(self) -> Tuple[str, Dict[str, Any]]:
        while (next_user_input := self._request_input()) == "":
            pass

        user_input, args = self._parse_input(next_user_input)
        return user_input, args

    def prompt(self, multiline=False):
        bindings = KeyBindings()

        bindings.add("c-a")(named_commands.get_by_name("beginning-of-line"))
        bindings.add("c-b")(named_commands.get_by_name("backward-char"))
        bindings.add("c-e")(named_commands.get_by_name("end-of-line"))
        bindings.add("c-f")(named_commands.get_by_name("forward-char"))
        bindings.add("c-left")(named_commands.get_by_name("backward-word"))
        bindings.add("c-right")(named_commands.get_by_name("forward-word"))

        @bindings.add("c-c")
        def _(event: KeyPressEvent):
            if len(event.current_buffer.text) == 0 and not multiline:
                event.current_buffer.text = COMMAND_CLEAR[0]
                event.current_buffer.cursor_right(len(COMMAND_CLEAR[0]))
            else:
                event.app.exit(exception=KeyboardInterrupt, style="class:aborting")

        @bindings.add("c-d")
        def _(event: KeyPressEvent):
            if len(event.current_buffer.text) == 0:
                if not multiline:
                    event.current_buffer.text = COMMAND_QUIT[0]
                event.current_buffer.validate_and_handle()

        @bindings.add("c-r")
        def _(event: KeyPressEvent):
            if len(event.current_buffer.text) == 0:
                event.current_buffer.text = COMMAND_RERUN[0]
                event.current_buffer.validate_and_handle()

        try:
            return self.prompt_session.prompt(
                "> " if not multiline else "multiline> ",
                vi_mode=True,
                multiline=multiline,
                enable_open_in_editor=True,
                key_bindings=bindings,
            )
        except KeyboardInterrupt:
            return ""

    def request_pagination_input(self) -> str:
        self.pagination_active = True
        bindings = KeyBindings()
        action_taken = ""

        @bindings.add("space")
        def _(event: KeyPressEvent):
            nonlocal action_taken
            action_taken = "continue"
            event.app.exit(result="continue")

        @bindings.add("q")
        def _(event: KeyPressEvent):
            nonlocal action_taken
            action_taken = "quit"
            event.app.exit(result="quit")

        # Prompt the user and wait for input
        # We use a simple prompt, not the main one, with specific keybindings
        try:
            # Ensure the prompt is displayed correctly. Rich might interfere.
            # For simplicity, let's use a direct print for the prompt message
            # and rely on prompt_toolkit for the input character.
            print("[bold cyan]Press Space to continue, Q to quit...[/bold cyan]", end="", flush=True)
            # The message to prompt_session.prompt should be minimal or empty
            # as the main instruction is already printed.
            result = self.prompt_session.prompt(
                "", # Minimal prompt string
                key_bindings=bindings,
                is_password=False # To ensure input is not hidden
            )
            # If prompt_session.prompt returns due to keybinding exit, result is what's passed to event.app.exit
            # If user presses Enter without a binding, it might return empty or with current buffer.
            # We rely on action_taken set by our bindings.
            if action_taken: # ưu tiên action_taken được set bởi keybindings
                 result = action_taken
            elif result == "": # Heuristic: Enter might have been pressed without specific binding hit
                 result = "continue" # Default to continue if Enter is pressed

        except KeyboardInterrupt: # Handle Ctrl+C during pagination prompt
            result = "quit"
        finally:
            self.pagination_active = False
            # Clear the prompt message line if possible or print newline
            # This depends on how Rich and prompt_toolkit interact.
            # A simple newline might be best to ensure cursor is on a new line.
            print()


        return result if result in ["continue", "quit"] else "continue"


    def _request_input(self):
        line = self.prompt()

        if line != "\\":
            return line

        return self.prompt(multiline=True)

    def _parse_input(self, input: str) -> Tuple[str, Dict[str, Any]]:
        input, args = parse_args(input)
        return input, args
