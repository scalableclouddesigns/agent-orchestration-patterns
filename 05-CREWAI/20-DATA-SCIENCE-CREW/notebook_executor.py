"""NotebookCodeExecutor: the course's custom CrewAI tool (course file: notebookExecutor.py).

Lets an agent run Python code it has written, inside a namespace you pass in (the notebook's or
script's globals). Variables the code creates, such as X_train or trained_model, persist there,
so the next agent can use them.

SECURITY WARNING: this runs LLM-generated code with exec() in your own process, with your files,
network access and credentials. It can also pip install any package the LLM names. Run it only
on a machine and dataset you are happy to expose, ideally in a throwaway virtual environment or
container. CrewAI's docs now recommend a dedicated sandbox service (E2B or Modal) for code
execution; see the module README.
"""

import io
import subprocess
import sys
from contextlib import redirect_stdout
from typing import Any, Dict, List, Optional, Type

import numpy as np
import pandas as pd
from crewai.tools import BaseTool
from pydantic import BaseModel, Field, PrivateAttr


class NotebookCodeExecutorSchema(BaseModel):
    """Arguments the LLM fills in when it calls the tool."""

    code: str = Field(description="The Python code to execute.")
    required_libraries: Optional[List[str]] = Field(
        default=None,
        description="A list of Python library names that need to be installed using pip before executing the code. Example: ['seaborn', 'pandas']",
    )


class NotebookCodeExecutor(BaseTool):
    name: str = "Notebook Code Executor"
    description: str = (
        "Executes Python code directly using a provided execution namespace (like the notebook's globals) and installs required libraries using pip. "
        "IMPORTANT: Allows access and modification of variables in the provided namespace. "
        "Use this for data analysis, preprocessing, modeling, etc. "
        "Input must be the Python code string and an optional list of libraries to install. "
        "Include print() statements in your code to see results. Returns stdout/stderr."
    )
    args_schema: Type[BaseModel] = NotebookCodeExecutorSchema

    # A private attribute, so Pydantic does not try to validate or serialize the namespace
    _execution_namespace: Dict[str, Any] = PrivateAttr(default_factory=dict)

    def __init__(self, namespace: Dict[str, Any] = None, **kwargs):
        # Let BaseTool/Pydantic initialize first, then attach the shared namespace
        super().__init__(**kwargs)
        if namespace is not None:
            self._execution_namespace = namespace
            # Make sure the generated code can use pd and np without importing them
            self._execution_namespace.setdefault("pd", pd)
            self._execution_namespace.setdefault("np", np)

    def _run(self, code: str, required_libraries: Optional[List[str]] = None) -> str:
        """Install any requested libraries, then execute the code in the shared namespace."""
        installation_log = ""

        # 1. Install required libraries with the current interpreter's pip
        if required_libraries:
            installation_log += "--- Installing Libraries ---\n"
            for lib in required_libraries:
                installation_log += f"Attempting to install {lib}...\n"
                try:
                    process = subprocess.run(
                        [sys.executable, "-m", "pip", "install", lib],
                        capture_output=True,
                        text=True,
                        check=False,
                        timeout=120,
                    )
                    if process.returncode == 0:
                        installation_log += f"Successfully installed {lib}.\n"
                    else:
                        installation_log += (
                            f"Failed to install {lib}. RetCode: {process.returncode}\nStderr: {process.stderr}\n"
                        )
                except Exception as e:
                    installation_log += f"Error installing {lib}: {e}\n"
            installation_log += "--- Library Installation Finished ---\n\n"

        # 2. Execute the code, capturing everything it prints. Errors are returned to the
        #    agent as text, so it can read the traceback and try again.
        execution_log = "--- Executing Code ---\n"
        output_buffer = io.StringIO()
        try:
            with redirect_stdout(output_buffer):
                exec(code, self._execution_namespace)

            execution_output = output_buffer.getvalue()
            execution_log += (
                f"Code executed successfully. Output:\n```output\n{execution_output or '[No Print Output]'}\n```\n"
            )
            return installation_log + execution_log

        except Exception as e:
            error_message = f"Error executing code: {type(e).__name__}: {e}\n"
            partial_output = output_buffer.getvalue()
            if partial_output:
                error_message += f"Captured output before error:\n```output\n{partial_output}\n```\n"
            execution_log += error_message
            return installation_log + execution_log
