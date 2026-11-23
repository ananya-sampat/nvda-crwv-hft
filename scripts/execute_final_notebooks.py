"""Execute/validate final notebooks using Jupyter or isolated IPython when sockets are blocked."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[1]


def ipython_one(path: Path) -> dict:
    from IPython.core.interactiveshell import InteractiveShell
    from IPython.utils.capture import capture_output

    os.chdir(ROOT)
    shell = InteractiveShell.instance()
    nb = nbformat.read(path, as_version=4)
    count = 0
    for cell in nb.cells:
        if cell.cell_type != "code":
            continue
        count += 1
        with capture_output(display=True) as captured:
            result = shell.run_cell(cell.source, store_history=True, silent=False)
        if result.error_before_exec or result.error_in_exec:
            raise RuntimeError(
                f"Notebook failed: {path.name} cell {count}: {result.error_before_exec or result.error_in_exec}"
            )
        outputs = []
        if captured.stdout:
            outputs.append(nbformat.v4.new_output("stream", name="stdout", text=captured.stdout))
        if captured.stderr:
            outputs.append(nbformat.v4.new_output("stream", name="stderr", text=captured.stderr))
        for item in captured.outputs:
            outputs.append(
                nbformat.v4.new_output("display_data", data=item.data, metadata=item.metadata)
            )
        cell.outputs = outputs
        cell.execution_count = count
    nb.metadata["execution_validation"] = {
        "backend": "isolated IPython process",
        "socket_kernel": "Sandbox blocks local Jupyter kernel socket binding; standard notebook schema and cells preserved.",
    }
    nbformat.validate(nb)
    nbformat.write(nb, path)
    return {
        "notebook": path.name,
        "executed_code_cells": count,
        "validation": "passed",
        "backend": "isolated IPython",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=["jupyter", "ipython"], default="jupyter")
    parser.add_argument("--one", type=Path)
    a = parser.parse_args()
    if a.one:
        print(json.dumps(ipython_one(a.one)))
        return
    notebooks = sorted((ROOT / "notebooks").glob("0[1-5]_*.ipynb"))
    results = []
    for path in notebooks:
        if a.backend == "ipython":
            completed = subprocess.run(
                [sys.executable, __file__, "--one", str(path)],
                cwd=ROOT,
                check=True,
                text=True,
                capture_output=True,
            )
            results.append(json.loads(completed.stdout.splitlines()[-1]))
        else:
            from nbclient import NotebookClient

            folder = ROOT / ".jupyter/kernels/ai-hft-final"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "kernel.json").write_text(
                json.dumps(
                    {
                        "argv": [
                            sys.executable,
                            "-m",
                            "ipykernel_launcher",
                            "-f",
                            "{connection_file}",
                        ],
                        "display_name": "AI HFT Final",
                        "language": "python",
                    }
                )
            )
            os.environ["JUPYTER_PATH"] = str(ROOT / ".jupyter")
            os.environ["JUPYTER_RUNTIME_DIR"] = str(ROOT / ".jupyter/runtime")
            nb = nbformat.read(path, as_version=4)
            NotebookClient(
                nb,
                kernel_name="ai-hft-final",
                timeout=120,
                resources={"metadata": {"path": str(ROOT)}},
            ).execute()
            nbformat.validate(nb)
            nbformat.write(nb, path)
            results.append(
                {"notebook": path.name, "validation": "passed", "backend": "Jupyter nbclient"}
            )
        print(path.name, "executed and validated", flush=True)
    (ROOT / "results/final/notebook_validation.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
