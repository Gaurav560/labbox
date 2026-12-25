"""What the pages say, against what the labs and the code really do (25 December, after a strict learner's walk).

The home page named Java 21 and Redis 7.4 months after the labs had moved on, the pricing page promised tasks that a free
learner never reaches, and the FAQ an API key that does not exist. These numbers and promises are compared here, so the
next change of a lab or a setting says which sentence to change with it. The pages are read as text, no browser needed.
LABBOX_FRONTEND names another design's frontend folder; by default the one of this repository is read."""
import os
import re
from pathlib import Path

import pytest

from app import billing, custom_labs, labs
from app.config import Settings
from app.jarvis_live import session as jarvis_session

ROOT = Path(__file__).resolve().parents[2]
PAGES = Path(os.environ.get("LABBOX_FRONTEND") or ROOT / "frontend") / "src"
LABS = labs.load_labs(ROOT / "labs")
LISTED = [lab for lab in LABS.values() if lab.listed]


def setting(name: str):
    return Settings.model_fields[name].default


def read(*parts: str) -> str:
    return PAGES.joinpath(*parts).read_text(encoding="utf-8")


# ---------- the home page's machines ----------

def _base_files(lab_id: str) -> dict[str, str]:
    """The Dockerfiles behind a lab's machine, by image name ("java", "python", "base"), from the lab's own down."""
    text, found = (ROOT / "labs" / lab_id / "Dockerfile").read_text(), {}
    while (base := re.findall(r"^FROM labbox/([a-z-]+):v\d+", text, re.M)) and (ROOT / "images" / base[-1]).is_dir():
        text = (ROOT / "images" / base[-1] / "Dockerfile").read_text()
        found[base[-1]] = text
    return found


def _real_versions(lab_id: str) -> dict[str, str]:
    """What a lab's machine and its services have, read from the files they are built from."""
    folder, bases, out = ROOT / "labs" / lab_id, _base_files(lab_id), {}

    def look(name: str, text: str, pattern: str) -> None:
        m = re.search(pattern, text, re.M)
        if m:
            out[name] = m.group(1)

    look("Ubuntu", bases.get("base", ""), r"^FROM ubuntu:([\d.]+)")
    look("Python", bases.get("python", ""), r"^# labbox/python: Python ([\d.]+)")
    look("Java", bases.get("java", ""), r"^FROM eclipse-temurin:(\d+)-jdk")
    for file in (folder / "warm" / "requirements.txt", folder / "warm" / "pom.xml"):
        text = file.read_text() if file.is_file() else ""
        look("LangChain", text, r"^langchain==([\d.]+)")
        look("Spring Boot", text, r"<artifactId>spring-boot-starter-parent</artifactId>\s*<version>([\d.]+)</version>")
        look("Spring AI", text, r"<spring-ai\.version>([\d.]+)<")
    for service in LABS[lab_id].services:
        look("PostgreSQL", service.image, r"^postgres:([\d.]+)$")
        look("Redis", service.image, r"^redis:([\d.]+)$")
    return out


def test_the_home_pages_machines_have_the_versions_of_the_labs():
    if not (PAGES / "components" / "UkiyoMachine.tsx").is_file():
        pytest.skip("this design's home page has no machine demo")
    demo = read("components", "UkiyoMachine.tsx")
    linux = re.search(r'^const LINUX = P\("linux", "([^"]+)"', demo, re.M).group(1)
    shown = re.findall(r'\{ id: "([a-z0-9-]+)", label: "[^"]+", challenge: "[^"]+",\s*pieces: \[(.*?)\] \}', demo, re.S)
    assert len(shown) >= 9
    wrong, compared = [], 0
    for lab_id, pieces in shown:
        assert lab_id in LABS and LABS[lab_id].listed, f"{lab_id} is not a lab a visitor can find"
        real = _real_versions(lab_id)
        for name in ([linux] if re.search(r"\bLINUX\b", pieces) else []) + re.findall(r'"([^"]+)"', pieces):
            m = re.fullmatch(r"(Ubuntu|Python|Java|LangChain|Spring Boot|Spring AI|PostgreSQL|Redis) (\d[\d.]*)", name)
            if not m:
                continue
            compared += 1
            product, says = m.groups()
            if product not in real or real[product].split(".")[: says.count(".") + 1] != says.split("."):
                wrong.append(f"{lab_id}: the page says {name}, the lab has {real.get(product, 'none')}")
    assert compared >= 15 and not wrong, "\n".join(wrong)


# ---------- the pricing page and the FAQ ----------

def test_the_pricing_page_promises_what_the_code_does():
    page = read("pages", "InfoPages.tsx")
    assert setting("FREE_STEPS") == 5 and page.count("first five scenes of every course") >= 2
    for old in ("five lessons", "free lessons", "with their tasks and checks", "Every Premium Read", "no 3-lab limit"):
        assert old not in page, old
    assert setting("CUSTOM_LAB_MONTHLY") == 2 and set(custom_labs.LANGS) == {"python", "javascript"}
    assert "Custom labs: two a month, built for you in Python or JavaScript" in page
    assert setting("JARVIS_DAILY_VOICE_MINUTES") == 20 and re.search(r"[Uu]p to 20 minutes a day", page)
    for plan in billing.PLANS.values():
        assert f"₹{plan['price_paise'] // 100:,} for {plan['months']} months" in page
    # "in every AI lab": the model gateway belongs to the AI labs, all of them and only them.
    assert re.search(r"every AI lab", page)
    assert {lab.id for lab in LISTED if lab.llm.enabled} == {lab.id for lab in LISTED if lab.track == "ai"}
    # "the five language labs use our own lighter one": every other lab has VS Code.
    if "VS Code; the five language labs" in page:
        lite = [lab for lab in LISTED if not lab.ide]
        assert len(lite) == 5 and {lab.track for lab in lite} == {"languages"}


def test_nothing_is_said_of_a_password_or_of_a_key_that_does_not_exist():
    page = read("pages", "InfoPages.tsx")
    assert "your password" not in page and "username and" not in page  # sign-in is with Google or GitHub only
    faq = re.search(r'q: "What is the Token Factory\?",\s*a: (.*?)</p>', page, re.S)
    if faq:
        assert "Coming soon" in faq.group(1)
    if (PAGES / "components" / "HomeAiTools.tsx").is_file():
        assert "Coming soon" in read("components", "HomeAiTools.tsx").split("export default")[1]
    assert not re.search(r"Token Factory|API key", jarvis_session.GUEST_NOTE)  # nor does Jarvis promise one to visitors
