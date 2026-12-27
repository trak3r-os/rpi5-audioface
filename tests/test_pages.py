# SPDX-License-Identifier: GPL-3.0-or-later
"""The web pages: the graph of screens that the front page's panel follows, that the built pages are up to date and
their links lead somewhere, that the wiring they show is the one the code uses, and the copy for the web site."""

import collections
import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PAGES = {"front": "docs/index.html", "guide": "docs/manual/index.html", "build": "docs/build/index.html"}


def tool(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / f"tools/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


demo = tool("ui-demo")
import inputs  # noqa: E402  (ui-demo has just made it importable)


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


@pytest.mark.parametrize("name, page", PAGES.items())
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


@pytest.fixture(scope="module")
def maker():
    """tools/build-manual.py, which needs more than the tests do."""
    pytest.importorskip("markdown")
    pytest.importorskip("PIL")
    return tool("build-manual")


def ids(source):
    return re.findall(r'\bid="([^"]+)"', source)


def references(source):
    """What a page links to or loads, but for the other sites and what it carries itself."""
    found = re.findall(r'\b(?:href|src|poster)="([^"]+)"', source)
    found += [part.split()[0] for group in re.findall(r'\bsrcset="([^"]+)"', source) if not group.startswith("data:")
              for part in group.split(",")]
    found += re.findall(r"url\(([^)]+)\)", source)
    return {target for target in found if not re.match(r"https?:|mailto:|data:", target)}


def dead(page, elsewhere=()):
    """The links of a page on disk that lead nowhere. `elsewhere`: folders whose files someone else provides."""
    lost = []
    for target in references(page.read_text()):
        path, _, anchor = target.partition("#")
        path = path.partition("?")[0]
        there = (page.parent / path).resolve() if path else page
        if any(there.is_relative_to(folder) for folder in elsewhere):
            continue
        there = there / "index.html" if there.is_dir() else there
        if not there.is_file() or (anchor and anchor not in ids(there.read_text())):
            lost.append(target)
    return lost


@pytest.mark.parametrize("page", PAGES.values())
def test_no_link_of_a_page_is_dead_and_no_id_is_used_twice(page):
    assert dead(ROOT / page) == []
    assert [i for i, times in collections.Counter(ids((ROOT / page).read_text())).items() if times > 1] == []


def test_every_part_of_the_build_guide_can_be_ticked():
    boxes = re.findall(r'<input type="checkbox"([^>]*)>', (ROOT / PAGES["build"]).read_text())
    names = [re.search(r'id="((?:bom|fit|pre|step|ok)-\w+)"', box)[1] for box in boxes]
    assert len(names) == len(set(names)) and sum(name.startswith("bom-") for name in names) >= 15


def rows(source, heading):
    """The cells of the first table after `heading`, without their tags."""
    table = re.search(r"<tbody>(.*?)</tbody>", source[source.index(heading):], re.S)[1]
    return [[re.sub(r"<.*?>", "", cell) for cell in re.findall(r"<td>(.*?)</td>", row, re.S)]
            for row in re.findall(r"<tr>(.*?)</tr>", table, re.S)]


def test_the_wiring_is_the_one_the_code_expects():
    """The physical pins of the build guide, the manual and docs/DISPLAY.md, against the defaults of the display."""
    header = {2: 3, 3: 5, 5: 29, 6: 31, 17: 11, 18: 12, 19: 35, 21: 40, 22: 15, 27: 13}     # GPIO: pin of the header
    pins = {name: header[gpio] for name, gpio in inputs.PINS.items()}
    expected = {"VCC": 1, "SDA": 3, "SCL": 5, "TRA": pins["a"], "TRB": pins["b"], "PUSH": pins["push"],
                "CONFIRM": pins["confirm"], "BACK": pins["back"]}
    built = (ROOT / PAGES["build"]).read_text()
    module = rows(built, "Display module to the Pi")
    assert {name: int(pin) for name, pin, _ in module} == {**expected, "GND": 9}
    for _, pin, what in module:
        assert "GPIO" not in what or header[int(what.split("GPIO&nbsp;")[1])] == int(pin)
    dac = rows(built, "DAC to the Pi")
    assert [(int(board), int(pin)) for board, pin, _ in dac] == [(n, n) for n in (2, 4, 6, 12, 35, 40)]
    for _, pin, what in dac:
        assert "GPIO" not in what or header[int(what.split("GPIO&nbsp;")[1])] == int(pin)
    drawn = re.search(r'<svg[^>]*aria-label="Wiring\. ([^"]+)"', built)[1]
    for name, pin in {**expected, "GND": 9}.items():
        assert f"module {name} to Pi pin {pin}," in drawn
    display = dict(re.findall(r"^\| (\w+) \| (\d+)\b", (ROOT / "docs/DISPLAY.md").read_text(), re.M))
    manual = dict(re.findall(r"^\| (?:OLED |Encoder )?(?:[AB] / )?(\w+)(?: switch)? \|[^|]*\| (\d+) \|$",
                             (ROOT / "docs/MANUAL.md").read_text(), re.M))
    assert {name: int(display[name]) for name in expected} == expected
    assert {name: int(manual[name]) for name in expected} == expected


def test_the_case_has_every_part_it_lists(maker):
    folder = ROOT / "hardware/enclosure"
    assert {path.stem for path in (folder / "stl").glob("*.stl")} == {part[0] for part in maker.PARTS}
    notes = (folder / "README.md").read_text()
    assert all(f"`stl/{part[0]}.stl`" in notes for part in maker.PARTS)
    source = (folder / "src/rpi-audio-enclosure.scad").read_text()
    listed = (ROOT / "tools/manual/build.html").read_text().split("Measure these before")[1].split("</ul>")[0]
    for name in re.findall(r"<code>(\w+)</code>", listed):
        assert re.search(rf"^(?:\w+ = [^;]+; *)*{name} *=", source, re.M), f"{name} is not a parameter of the case"


def test_the_copy_for_the_web_joins_the_other_projects(maker, tmp_path):
    front = (ROOT / PAGES["front"]).read_text()
    graph = [re.search(rf'id="{name}">(.*?)</script>', front, re.S)[1] for name in ("bitmaps", "moments")]
    site = tmp_path / "rpi-audio"
    (site / "media").mkdir(parents=True)
    (site / "media/overview.mp4").write_text("the film")
    maker.export(site, *graph)
    assert (site / "media/overview.mp4").read_text() == "the film"
    others = [tmp_path / name for name in ("o3chords", "zero-synth", "family.css")]
    for address, up in (("", "../"), ("manual/", "../../"), ("build/", "../../")):
        page = site / address / "index.html"
        source = page.read_text()
        strip = re.search(r'<nav class="family".*?</nav>', source, re.S)[0]
        assert re.findall(r'href="([^"]+)"', strip) == [up, f"{up}o3chords/", f"{up}rpi-audio/", f"{up}zero-synth/"]
        assert re.findall(r'<a href="[^"]+" aria-current="true">([^<]+)', strip) == ["rpi-audio"]
        assert f'<link rel="canonical" href="https://o3chords.com/rpi-audio/{address}">' in source
        assert all(f'<meta property="og:{name}"' in source for name in ("title", "description", "url", "image"))
        assert [link for link in dead(page, [*others, site / "media"]) if link != up] == []
    assert 'class="family"' not in front and "<video" not in front and "<video" in (site / "index.html").read_text()
