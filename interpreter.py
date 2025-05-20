import logging
from typing import Optional
from jupyter_client.manager import KernelManager
from queue import Empty
import time # Make sure time is imported

from gptcli.session import ChatListener # Assuming this path is correct


class CodeInterpreterSession:
    def __init__(self):
        self.logger = logging.getLogger("gptcli-code-interpreter")
        self.km: Optional[KernelManager] = KernelManager()
        self.client = None
        
        if self.km:
            try:
                self.km.start_kernel()
                self.client = self.km.client()
                if self.client:
                    self.client.start_channels()
                    self.execute("%colors NoColor")
                    self.execute("%load_ext autoreload")
                    self.execute("%autoreload 2")
                    self.execute("%matplotlib inline")
                    self.execute(
                        """
import matplotlib.pyplot as plt
plt.ioff()
"""
                    )
                else:
                    self.logger.error("Failed to start kernel client.")
                    if self.km.is_alive(): # Check before shutdown
                        self.km.shutdown_kernel(now=True)
                    self.km = None
            except Exception as e:
                self.logger.error(f"Exception during CodeInterpreterSession init: {e}", exc_info=True)
                if self.km and self.km.is_alive():
                    self.km.shutdown_kernel(now=True)
                self.km = None
                self.client = None
        else:
            self.logger.error("Failed to initialize KernelManager.")

    def execute(self, code: str) -> dict:
        if not self.client or not self.km or not self.km.is_alive():
            self.logger.error("Cannot execute code, kernel/client not available or not alive.")
            return {"text/plain": "Error: Kernel not available."}

        self.logger.debug(f"Executing code: '{code[:200]}...'" ) # Log truncated code
        msg_id = self.client.execute(code)
        state = "busy"
        output = {}
        
        execution_timeout = 30 
        start_time = time.time()

        while state != "idle":
            if time.time() - start_time > execution_timeout:
                self.logger.error(f"Execution timeout for code: {code[:200]}...")
                if self.km.is_alive():
                    self.km.interrupt_kernel()
                output["text/plain"] = "Error: Execution timed out."
                break
            try:
                msg = self.client.get_iopub_msg(timeout=1)
                content = msg["content"]
                msg_type = msg["msg_type"]

                if msg_type == "execute_result" or msg_type == "display_data":
                    output = content["data"]
                elif msg_type == "stream":
                    current_text = output.get("text/plain", "")
                    output["text/plain"] = current_text + content["text"] # Append stream output
                elif msg_type == "error":
                    tb = content.get("traceback")
                    if isinstance(tb, list):
                        output["text/plain"] = "\n".join(tb)
                    else:
                        output["text/plain"] = "Error: Malformed traceback received."
                    self.logger.error(f"Execution error: {output['text/plain']}")
                elif msg_type == "status":
                    state = content["execution_state"]
            except Empty:
                pass
            except KeyboardInterrupt:
                self.logger.warning("Execution interrupted by KeyboardInterrupt.")
                if self.km.is_alive():
                    self.km.interrupt_kernel()
                output["text/plain"] = "Execution interrupted."
                break 
            except Exception as e:
                self.logger.error(f"Exception while getting IOPub message: {e}", exc_info=True)
                output["text/plain"] = f"Error: Exception during message handling - {e}"
                break 

        self.logger.debug(f"Code execution result: {str(output)[:200]}...")
        return output

    def shutdown(self):
        self.logger.info("Shutting down kernel and client channels.")
        if self.client and self.client.channels_running:
            try:
                self.client.stop_channels()
            except Exception as e:
                self.logger.error(f"Error stopping client channels: {e}", exc_info=True)
        
        if self.km and self.km.is_alive():
            try:
                self.km.shutdown_kernel(now=True)
                if self.km.is_alive(): # Check again
                     self.logger.warning("Kernel did not shut down immediately after shutdown_kernel(now=True).")
            except Exception as e:
                self.logger.error(f"Error during kernel shutdown: {e}", exc_info=True)
        self.logger.info("Kernel shutdown process complete.")

    def __del__(self):
        needs_shutdown = False
        if self.client and self.client.channels_running:
            needs_shutdown = True
        if not needs_shutdown and self.km and self.km.is_alive():
            needs_shutdown = True
        
        if needs_shutdown:
             self.logger.warning("Kernel/client being shut down in __del__. Explicit shutdown is preferred.")
             self.shutdown()


class CodeInterpreterListener(ChatListener):
    def __init__(self, function_name: str):
        self.session: Optional[CodeInterpreterSession] = None
        self.function_name = function_name 
        self.logger = logging.getLogger(__name__)

    def _ensure_session(self):
        if self.session is None or \
           (self.session.km is None or not self.session.km.is_alive()) or \
           (self.session.client is None or not self.session.client.channels_running):
            if self.session: # If session exists but km or client is bad
                self.logger.warning("Session kernel or client was not alive/running. Resetting session.")
                self._reset_session()
            else: # If session is None
                self.logger.info("Creating new CodeInterpreterSession in _ensure_session.")
                self.session = CodeInterpreterSession()
            
            if self.session and \
               (self.session.km is None or not self.session.km.is_alive() or \
                self.session.client is None or not self.session.client.channels_running):
                self.logger.error("Failed to create or ensure a live kernel session.")
                self.session = None # Mark as unusable

    def _reset_session(self):
        self.logger.info("Resetting CodeInterpreterSession.")
        if self.session:
            self.session.shutdown()
        self.session = CodeInterpreterSession()
        if self.session and \
           (self.session.km is None or not self.session.km.is_alive() or \
            self.session.client is None or not self.session.client.channels_running):
            self.logger.error("Failed to create a live kernel in _reset_session.")
            self.session = None

    def on_chat_clear(self):
        self.logger.info("Chat cleared, shutting down CodeInterpreter session.")
        if self.session:
            self.session.shutdown()
            self.session = None

    def on_function_call(self, function_name: str, **kwargs) -> Optional[dict]:
        source: Optional[str] = None
        if function_name == self.function_name: 
            source = kwargs.get("source")
            if not isinstance(source, str):
                self.logger.error(f"Invalid source type for {self.function_name}: {type(source)}")
                return {"text/plain": f"Error: Invalid code source for {self.function_name}."}
        elif function_name == "pip_install":
            package_name = kwargs.get("package")
            if isinstance(package_name, str) and package_name.strip():
                source = f"%pip install -qq --no-color {package_name.strip()}"
            else:
                self.logger.error(f"Invalid or missing package name for pip_install: {package_name}")
                return {"text/plain": "Error: Invalid or missing package name for pip_install."}
        
        if not source:
            self.logger.debug(f"No source determined for function call: {function_name}")
            return None

        if function_name == "pip_install":
            self.logger.info(f"Resetting session for pip_install: {kwargs.get('package')}")
            self._reset_session()
        else:
            self._ensure_session()

        if self.session and self.session.km and self.session.km.is_alive() and self.session.client and self.session.client.channels_running:
            try:
                result = self.session.execute(source)
                return result
            except Exception as e:
                self.logger.error(f"Exception during code execution via function call: {e}", exc_info=True)
                self._reset_session() 
                return {"text/plain": f"Critical error during code execution: {e}. Session has been reset."}
        else:
            self.logger.error("CodeInterpreter session or kernel not available for execution. Attempting to reset.")
            self._reset_session() 
            if self.session and self.session.km and self.session.km.is_alive() and self.session.client and self.session.client.channels_running:
                 self.logger.info("Session re-initialized successfully after being found unavailable.")
                 return {"text/plain": "Error: Code interpreter session was unavailable but has been reset. Please try again."}
            else:
                self.logger.error("Failed to re-initialize session after it was found unavailable.")
                return {"text/plain": "Critical Error: Code interpreter session is unavailable and could not be restored."}
