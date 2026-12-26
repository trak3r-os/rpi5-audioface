# SPDX-License-Identifier: GPL-3.0-or-later
"""The web pages: the graph of screens that the front page's panel follows, and that the built pages are up to date."""

import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("ui_demo", ROOT / "tools/ui-demo.py")
demo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(demo)


@pytest.fixture(scope="module")
def made():
    """The whole graph, but with levels that move in large steps: with the real ones it takes four times longer."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(demo.ui, "LEVEL_STEP", 25)
        return demo.build()


def text(graph, node):
    return graph.texts[graph.nodes[node][0]]


def walked(made, name):
    graph, starts = made
    return demo.tour(graph, starts, *next(t[1:] for t in demo.TOURS if t[0] == name))


def test_every_control_leads_somewhere_that_exists(made):
    graph, _ = made
    exits = {demo.LIMIT, demo.LIVE, *(demo.PLACE - n for n in range(7))}
    assert all(to in exits or 0 <= to < len(graph.nodes) for node in graph.nodes for to in node[1:])
    assert all(0 <= node[0] < len(graph.clips) for node in graph.nodes)


def test_the_tour_connects_the_source(made):
    _, at = walked(made, "connect a source")
    assert text(made[0], at) == "Synth. USB host [on]. On 5-6. Push: channels"


def test_the_tour_changes_the_level(made):
    _, at = walked(made, "change a level")
    assert text(made[0], at).startswith("Mixer. Sound from it. 0%")


def test_the_tour_loads_the_scene_and_the_live_screen_shows_it(made):
    graph, _ = made
    _, at = walked(made, "load a scene")
    at = graph.nodes[at][5]                                   # the message goes away by itself
    assert text(graph, at) == "Practice. Loaded"
    home = graph.nodes[at][4]
    assert graph.kinds[home] == demo.HOME and graph.kinds[graph.nodes[home][4]] == demo.REST
    assert text(graph, graph.nodes[home][4]).startswith("Practice. IN")


def test_the_tour_of_a_silent_rig_ends_with_sound(made):
    graph, starts = made
    assert "muted" in text(graph, starts["trouble"])
    _, at = walked(made, "find out why it is silent")
    assert graph.kinds[at] == demo.REST and "Host audio on" in text(graph, at)


def test_the_pictures_are_the_interfaces_own(made):
    """Following the graph and running the interface with the same touches gives the same pixels."""
    graph, starts = made
    face, state = demo.interface(demo.START), demo.START
    at = graph.nodes[starts["places"][0]][4]
    for event in ("push", "push", "cw", "push", "cw", "push"):
        for command in face.handle(event, demo.status(state), 0.0):
            state = demo.apply(state, command)
        face.overlay.clear()
        at = graph.nodes[at][1 + demo.EVENTS.index(event)]
        face.levels = demo.levels(state, 0)
        canvas = demo.render.draw(demo.sh1106.Canvas(), face.render(demo.status(state), 0.0))
        assert b"".join(bytes(p) for p in canvas.pages) == graph.frames[graph.clips[graph.nodes[at][0]][0]], event


@pytest.mark.parametrize("name, page", [("front", "docs/index.html"), ("guide", "docs/manual/index.html")])
def test_the_built_page_is_up_to_date(name, page):
    built, looks = (ROOT / page).read_text(), ROOT / "tools/manual"
    assert not re.search(r"\{\{\w+\}\}", built), "a mark of the template was not filled in"
    for part in ("style.css", f"{name}.css", f"{name}.js"):
        assert (looks / part).read_text() in built, f"{part} changed: run tools/build-manual.py"
    around = re.split(r"\{\{\w+\}\}", (looks / f"{name}.html").read_text())
    assert all(part in built for part in around), "the template changed: run tools/build-manual.py"


def test_the_built_guide_has_every_chapter():
    built = (ROOT / "docs/manual/index.html").read_text()
    for title in re.findall(r"^#{2,3} (.+)$", (ROOT / "docs/MANUAL.md").read_text(), re.M):
        assert title == "Contents" or re.search(rf"<h[23] id=[^>]*>{re.escape(title)}</h", built), title
