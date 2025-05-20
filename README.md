# gpt-cli

Command-line interface for ChatGPT Claude and Bard.

![screenshot](https://github.com/kharvd/gpt-cli/assets/466920/ecbcccc4-7cfa-4c04-83c3-a822b6596f01)

## Features

### **Experimental** - Code Interpreter support (via Docker, primarily for OpenAI models)

- **Command-Line Interface**: Interact with ChatGPT or Claude directly from your terminal.
- **Model Customization**: Override the default model, temperature, and top_p values for each assistant, giving you fine-grained control over the AI's behavior.
- **Usage tracking**: Track your API usage with token count and price information.
- **Keyboard Shortcuts**: Use Ctrl-C, Ctrl-D, and Ctrl-R shortcuts for easier conversation management and input control.
- **Multi-Line Input**: Enter multi-line mode for more complex queries or conversations.
- **Markdown Support**: Enable or disable markdown formatting for chat sessions to tailor the output to your preferences.
- **Predefined Messages**: Set up predefined messages for your custom assistants to establish context or role-play scenarios.
- **Multiple Assistants**: Easily switch between different assistants, including general, dev, and custom assistants defined in the config file.
- **Flexible Configuration**: Define your assistants, model parameters, and API key in a YAML configuration file, allowing for easy customization and management.

## Code Interpreter

This tool includes an experimental Code Interpreter feature that allows language models (primarily OpenAI's models that support function calling) to execute Python code in a sandboxed Docker environment.

**Security Warning:** Letting an LLM execute arbitrary code is potentially unsafe. This feature runs the code execution environment within a Docker container for isolation. Use at your own risk and only with models you trust. Ensure your Docker setup is secure.

### How it Works
- When an assistant with code execution enabled makes a request to run Python code, `gpt-cli` uses OpenAI's function/tool calling capabilities.
- The Python code is executed in an IPython kernel running inside a dedicated Docker container.
- Results from the code execution, including text output, errors, and images (e.g., Matplotlib plots), are sent back to the model.
- For image display, `imgcat` is used, which works well with iTerm2 and compatible terminals.

### Supported Models
This feature relies on the language model's ability to effectively use tools (function calling). It is best used with OpenAI models like `gpt-4-0613`, `gpt-3.5-turbo-0613`, and newer versions that are optimized for tool usage. While other models (Anthropic Claude, Google PaLM) will not crash the application if code execution is enabled for an assistant, they will not actually execute code.

### Configuration
To enable the Code Interpreter for an assistant, you need to configure it in your `gpt.yml` file (usually located at `~/.config/gpt-cli/gpt.yml`).

1.  **Set `enable_code_execution: True` for your desired assistant.**
2.  **Ensure the model used by the assistant is an OpenAI model capable of function/tool calling.**

Example `gpt.yml` snippet for a Python code interpreter assistant:

```yaml
assistants:
  python_interpreter:
    model: gpt-4-0613 # Or another suitable OpenAI model
    enable_code_execution: True
    messages:
      - { role: system, content: "You are a helpful assistant with access to a Python environment. You can execute Python code to help with user requests. You can install missing Python packages using the provided 'pip_install' tool. The user can see the code you are executing and its output. Pre-installed packages: numpy, matplotlib, scipy, scikit-learn, pandas, ipython, ipykernel." }
```

### Docker Setup and Usage

The Code Interpreter **must** be run inside the provided Docker container for security and dependency management.

1.  **Prepare your configuration (if customizing beyond defaults):**
    If you don't have a `gpt.yml` file, you can create one. For example, in `~/.config/gpt-cli/gpt.yml` or a local `./gpt.yml` to be mounted into Docker.
    ```bash
    # mkdir -p ~/.config/gpt-cli # Ensure directory exists
    # touch ~/.config/gpt-cli/gpt.yml # Create if it doesn't exist
    ```
    Edit this `gpt.yml` to add your OpenAI API key and the code interpreter assistant configuration as shown in the example above.

2.  **Create a mount directory for persistent data (optional but recommended):**
    This directory will be used to persist your `gpt.yml` (if you want to manage it outside the container), chat history, and logs across Docker runs.
    ```bash
    mkdir -p ./mnt 
    ```
    *(Ensure your `gpt.yml` has paths like `/mnt/gpt.log` and `/mnt/history` if using this mount point for those files, as these paths will be relative to the container's filesystem).*

3.  **Build the Docker image:**
    From the root of the `gpt-cli` repository:
    ```bash
    docker build -t gpt-cli .
    ```

4.  **Run the Docker container:**
    ```bash
    docker run --rm -it \
        -v ./mnt:/mnt \
        # Optional: Mount your local gpt.yml if you prefer to manage it outside ./mnt
        # For example, if your gpt.yml is at ~/.config/gpt-cli/gpt.yml on your host:
        # -v ~/.config/gpt-cli/gpt.yml:/root/.config/gpt-cli/gpt.yml \ 
        gpt-cli python gptcli/gpt.py python_interpreter 
        # Replace 'python_interpreter' with your assistant name
    ```
    - The `-v ./mnt:/mnt` mounts the `mnt` directory from your host into the container at `/mnt`. This allows `gpt.yml` (if placed or symlinked in `./mnt` and configured with paths like `/mnt/history`) and other data like logs/history to persist.
    - The Dockerfile sets `GPTCLI_ALLOW_CODE_EXECUTION=1` internally, enabling the code execution capability.
    - The entrypoint is `python gptcli/gpt.py`. You then specify your configured assistant name.

### Key Interpreter Features
- **Package Installation:** The interpreter assistant can use a `pip_install` function to install Python packages within the Docker session (e.g., if the model says `pip_install(package="requests")`).
- **Plotting:** Matplotlib plots are automatically rendered as inline images in compatible terminals (e.g., iTerm2).

## Installation

This install assumes a Linux/OSX machine with Python and pip available.
```bash
pip install gpt-command-line
```

Install latest version from source:
```bash
pip install git+https://github.com/kharvd/gpt-cli.git
```

Or install by cloning the repository manually:
```bash
git clone https://github.com/kharvd/gpt-cli.git
cd gpt-cli
pip install .
```

Add the OpenAI API key to your `.bashrc` file (in the root of your home folder).
In this example we use nano, you can use any text editor.

```
nano ~/.bashrc
export OPENAI_API_KEY=<your_key_here>
```

Run the tool

```
gpt
```

You can also use a `gpt.yml` file for configuration. See the [Configuration](README.md#Configuration) section below.

## Usage

Make sure to set the `OPENAI_API_KEY` environment variable to your OpenAI API key (or put it in the `~/.config/gpt-cli/gpt.yml` file as described below).

```
usage: gpt [-h] [--no_markdown] [--model MODEL] [--temperature TEMPERATURE] [--top_p TOP_P]
              [--log_file LOG_FILE] [--log_level {DEBUG,INFO,WARNING,ERROR,CRITICAL}]
              [--prompt PROMPT] [--execute EXECUTE] [--no_stream]
              [{dev,general,bash}]

Run a chat session with ChatGPT. See https://github.com/kharvd/gpt-cli for more information.

positional arguments:
  {dev,general,bash}
                        The name of assistant to use. `general` (default) is a generally helpful
                        assistant, `dev` is a software development assistant with shorter
                        responses. You can specify your own assistants in the config file
                        ~/.config/gpt-cli/gpt.yml. See the README for more information.

optional arguments:
  -h, --help            show this help message and exit
  --no_markdown         Disable markdown formatting in the chat session.
  --model MODEL         The model to use for the chat session. Overrides the default model defined
                        for the assistant.
  --temperature TEMPERATURE
                        The temperature to use for the chat session. Overrides the default
                        temperature defined for the assistant.
  --top_p TOP_P         The top_p to use for the chat session. Overrides the default top_p defined
                        for the assistant.
  --log_file LOG_FILE   The file to write logs to. Supports strftime format codes.
  --log_level {DEBUG,INFO,WARNING,ERROR,CRITICAL}
                        The log level to use
  --prompt PROMPT, -p PROMPT
                        If specified, will not start an interactive chat session and instead will
                        print the response to standard output and exit. May be specified multiple
                        times. Use `-` to read the prompt from standard input. Implies
                        --no_markdown.
  --execute EXECUTE, -e EXECUTE
                        If specified, passes the prompt to the assistant and allows the user to
                        edit the produced shell command before executing it. Implies --no_stream.
                        Use `-` to read the prompt from standard input.
  --no_stream           If specified, will not stream the response to standard output. This is
                        useful if you want to use the response in a script. Ignored when the
                        --prompt option is not specified.
  --no_price            Disable price logging.
```

Type `:q` or Ctrl-D to exit, `:c` or Ctrl-C to clear the conversation, `:r` or Ctrl-R to re-generate the last response.
To enter multi-line mode, enter a backslash `\` followed by a new line. Exit the multi-line mode by pressing ESC and then Enter.

You can override the model parameters using `--model`, `--temperature` and `--top_p` arguments at the end of your prompt. For example:

```
> What is the meaning of life? --model gpt-4 --temperature 2.0
The meaning of life is subjective and can be different for diverse human beings and unique-phil ethics.org/cultuties-/ it that reson/bdstals89im3_jrf334;mvs-bread99ef=g22me
```

The `dev` assistant is instructed to be an expert in software development and provide short responses.

```bash
$ gpt dev
```

The `bash` assistant is instructed to be an expert in bash scripting and provide only bash commands. Use the `--execute` option to execute the commands. It works best with the `gpt-4` model.

```bash
gpt bash -e "How do I list files in a directory?"
```

This will prompt you to edit the command in your `$EDITOR` it before executing it.

## Configuration

You can configure the assistants in the config file `~/.config/gpt-cli/gpt.yml`. The file is a YAML file with the following structure (see also [config.py](./gptcli/config.py))

```yaml
default_assistant: <assistant_name>
markdown: False
openai_api_key: <openai_api_key>
anthropic_api_key: <anthropic_api_key>
log_file: <path>
log_level: <DEBUG|INFO|WARNING|ERROR|CRITICAL>
assistants:
  <assistant_name>:
    model: <model_name>
    temperature: <temperature>
    top_p: <top_p>
    messages:
      - { role: <role>, content: <message> }
      - ...
  <assistant_name>:
    ...
```

You can override the parameters for the pre-defined assistants as well. You can also specify `history_file` and `log_file` for chat history and application logs. When using Docker, it's common to set these to paths within a mounted volume (e.g., `/mnt/history` and `/mnt/gpt.log`) to persist them outside the container.

You can specify the default assistant to use by setting the `default_assistant` field. If you don't specify it, the default assistant is `general`. You can also specify the `model`, `temperature` and `top_p` to use for the assistant. If you don't specify them, the default values are used. These parameters can also be overridden by the command-line arguments.

Example:

```yaml
default_assistant: dev
markdown: True
openai_api_key: <openai_api_key>
assistants:
  pirate:
    model: gpt-4
    temperature: 1.0
    messages:
      - { role: system, content: "You are a pirate." }
```

```
$ gpt pirate

> Arrrr
Ahoy, matey! What be bringing ye to these here waters? Be it treasure or adventure ye seek, we be sailing the high seas together. Ready yer map and compass, for we have a long voyage ahead!
```

## Known Issues and Limitations

- **Code Interpreter Stability:** While efforts have been made to stabilize the IPython kernel used by the Code Interpreter, issues (like kernel hangs) could still occur, especially with complex code or rapid package installations. Testing in your environment is recommended.
- **Model Support for Code Interpreter:** Code execution relies heavily on the model's ability to use tools/functions. It is primarily designed for and tested with OpenAI's function-calling models. Other models will not execute code.
- **Price Tracking for Code Interpreter:** Token counting for OpenAI API calls involving function/tool usage is complex. The current price tracking might not be fully accurate for interactions involving the Code Interpreter.
- **arm64 Docker:** The original author of the Code Interpreter feature noted potential instability with some Python packages on arm64 Docker. If you encounter issues on arm64, running with the `--no_price` flag (to disable price logging, which uses the Rich library) was suggested as a potential workaround for some instabilities.

## Other chat bots

### Anthropic Claude

To use Claude, you should have an API key from [Anthropic](https://console.anthropic.com/) (currently there is a waitlist for API access). After getting the API key, you can add an environment variable

```bash
export ANTHROPIC_API_KEY=<your_key_here>
```

or a config line in `~/.config/gpt-cli/gpt.yml`:

```yaml
anthropic_api_key: <your_key_here>
```

Now you should be able to run `gpt` with `--model claude-v1` or `--model claude-instant-v1`:

```bash
gpt --model claude-v1
```

### Google Bard (PaLM 2)
Similar to Claude, set the Google API key

```bash
export GOOGLE_API_KEY=<your_key_here>
```
or a config line:
```yaml
google_api_key: <your_key_here>
```

Run `gpt` with the correct model:
```bash
gpt --model chat-bison-001
```
