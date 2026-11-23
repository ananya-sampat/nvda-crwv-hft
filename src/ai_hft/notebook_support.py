"""Small, read-only notebook interface to reconciled final artifacts."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from IPython.display import Image, display


def root() -> Path:
    current = Path.cwd().resolve()
    for folder in [current, *current.parents]:
        if (folder / "configs/final_strategy.json").exists():
            return folder
    raise FileNotFoundError("Open the notebook from the project or notebooks directory")


def table(name: str) -> pd.DataFrame:
    return pd.read_csv(root() / "results/final/tables" / (name + ".csv"))


def private_table(name: str) -> pd.DataFrame:
    return pd.read_csv(root() / "results/final/private" / (name + ".csv"))


def figure(name: str, width: int = 850) -> None:
    display(Image(filename=str(root() / "results/figures" / (name + ".png")), width=width))
