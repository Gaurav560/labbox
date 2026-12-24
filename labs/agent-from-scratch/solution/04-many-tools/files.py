"""Three tools for the team's handbook: list its files, read one, write a new one. The model chooses the file names, so
every name is checked before a file is opened. Finished code: it needs your @tool and your run_tool() from tools.py.

  python files.py "What do we do with an oxygen cylinder that is one third full?"
"""
import sys
from pathlib import Path

import agent
import tools

FOLDER = (Path(__file__).parent / "handbook").resolve()
MAX_CHARS = 4000  # a very long file would push everything else out of the conversation (chapter 5)


def inside(name: str) -> Path:
    """The path of a file in the handbook. A name that leads out of the folder raises ValueError."""
    path = (FOLDER / name).resolve()  # works out every ".." and every link
    if not path.is_relative_to(FOLDER):
        raise ValueError(f"{name} is outside the handbook; use a name from list_files")
    return path


@tools.tool
def list_files() -> list:
    """The names of the files in the team's handbook: how to look after each kind of gear."""
    return sorted(p.name for p in FOLDER.iterdir())


@tools.tool
def read_file(name: str) -> str:
    """The text of one file in the handbook."""
    path = inside(name)
    if not path.is_file():
        raise ValueError(f"there is no file {name}; the files are {', '.join(list_files())}")
    return path.read_text(encoding="utf-8")[:MAX_CHARS]


@tools.tool
def write_file(name: str, text: str) -> dict:
    """Write a new file into the handbook. It never replaces a file that is there."""
    path = inside(name)
    if path.exists():
        raise ValueError(f"{name} exists already; choose another name")
    path.write_text(text.rstrip() + "\n", encoding="utf-8")
    return {"written": name, "characters": len(text)}


if __name__ == "__main__":
    print(agent.run(" ".join(sys.argv[1:]) or "What do we do with an oxygen cylinder that is one third full?"))
