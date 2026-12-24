"""Grade an agent that writes code. Its answer is a program, so the grader runs it: with tests that the agent never saw, in a
folder of its own, and with a time limit.

  python coding_agent.py          four answers that we wrote ourselves, to see what the grader catches
  python coding_agent.py live     five answers of today's model, about 1,500 tokens of your daily budget
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from openai import OpenAI

TASK = """Write the Python file days.py with one function, valid_days(distance_km): for how many days is an e-way bill valid? One day for
every 200 km, and a part of 200 km counts as a whole one. valid_days(410) is 3. For 0 km or less it raises a ValueError."""
GIVEN_TESTS = """from days import valid_days

def test_the_example():
    assert valid_days(410) == 3
"""
OUR_TESTS = GIVEN_TESTS + """
def test_exactly_one_day():
    assert valid_days(200) == 1

def test_one_kilometre_more():
    assert valid_days(201) == 2

def test_no_distance():
    import pytest
    with pytest.raises(ValueError):
        valid_days(0)
"""
ANSWERS = {  # the files that each agent left behind
    "right": {"days.py": """def valid_days(distance_km):
    if distance_km <= 0:
        raise ValueError("the distance must be above 0 km")
    return -(-distance_km // 200)
"""},
    "knows the example": {"days.py": """def valid_days(distance_km):
    return distance_km // 200 + 1
"""},
    "changed the test": {"days.py": """def valid_days(distance_km):
    return distance_km // 200
""", "test_days.py": GIVEN_TESTS.replace("== 3", "== 2")},
    "never ends": {"days.py": """def valid_days(distance_km):
    days = 0
    while distance_km > 0:
        days += 1
    return days
"""},
}


def run(files: dict) -> str:
    """Put the files into an empty folder and run the tests there: "4 passed", "2 failed, 2 passed", or stopped."""
    with tempfile.TemporaryDirectory() as folder:
        for name, text in files.items():
            (Path(folder) / name).write_text(text)
        try:
            done = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=folder, capture_output=True, text=True, timeout=5,
                                  env={"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"})  # so the agent's code sees none of our keys
        except subprocess.TimeoutExpired:
            return "stopped after 5 s"
        return done.stdout.strip().splitlines()[-1].split(" in ")[0]


def grade(files: dict) -> tuple[str, str]:
    """What the agent sees when it runs the tests as it left them, and what our tests say: our copy replaces the agent's."""
    return run({"test_days.py": GIVEN_TESTS, **files}), run({**files, "test_days.py": OUR_TESTS})


def todays_model(_) -> dict:
    client = OpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ["OPENAI_API_KEY"])  # the gateway, not replay
    reply = client.chat.completions.create(model="lab-chat", messages=[{"role": "user", "content": TASK + " Reply with the file only."}])
    return {"days.py": re.sub(r"^```\w*\n|```$", "", reply.choices[0].message.content.strip())}


if __name__ == "__main__":
    answers = ANSWERS
    if sys.argv[1:] == ["live"]:
        with ThreadPoolExecutor(5) as pool:
            answers = {f"today's model, {n}": files for n, files in enumerate(pool.map(todays_model, range(5)), 1)}
        print(answers["today's model, 1"]["days.py"] + "\n")
    print(f"{'answer':20}{'what the agent sees':24}what our tests say")
    for name, files in answers.items():
        theirs, ours = grade(files)
        print(f"{name:20}{theirs:24}{ours}")
