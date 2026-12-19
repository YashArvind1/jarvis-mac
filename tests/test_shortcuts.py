"""Personal shortcuts: sites, apps, site search and routines run with no model (local patch)."""

from freefall import instant

TOML = """
browser = "Google Chrome"
[sites]
youtube = "https://www.youtube.com"
notion = "https://www.notion.so"
evil = "javascript:alert(1)"
[apps]
code = "Visual Studio Code"
[search]
youtube = "https://www.youtube.com/results?search_query={q}"
[routines]
"dev mode" = ["code", "notion", "press cmd+1"]
[routine_aliases]
"dev mode" = ["coding mode"]
"""


def table(tmp_path):
    (tmp_path / instant.SHORTCUTS_FILE).write_text(TOML)
    return instant.load_shortcuts(tmp_path)


def lines(text, t):
    hit = instant.match(text, shortcuts=t)
    return instant.plan(hit, 100, 100) if hit else None


def test_sites_open_in_a_new_browser_tab(tmp_path):
    t = table(tmp_path)
    want = ['open "Google Chrome"', "wait 600", "press cmd+t", 'type "https://www.youtube.com\\n"']
    for said in ("open YouTube.", "Go to you tube", "please open my youtube", "youtube"):
        assert lines(said, t) == want, said


def test_site_search_both_word_orders(tmp_path):
    t = table(tmp_path)
    url = 'type "https://www.youtube.com/results?search_query=MKBHD+phone+awards\\n"'
    assert lines("Search YouTube for MKBHD phone awards.", t)[-1] == url
    assert lines("play MKBHD phone awards on youtube", t)[-1] == url


def test_apps_and_routines(tmp_path):
    t = table(tmp_path)
    assert lines("open code", t) == ['open "Visual Studio Code"']
    got = lines("Coding mode.", t)
    assert got[:2] == ['open "Visual Studio Code"', "wait 400"]
    assert 'type "https://www.notion.so\\n"' in got and got[-1] == "press cmd+1"
    assert lines("start dev mode", t) == got


def test_only_web_urls_and_unknown_phrases_fall_through(tmp_path):
    t = table(tmp_path)
    assert "evil" not in t["sites"]
    assert instant.match("open evil", shortcuts=t).kind == "open"  # the ordinary app lookup
    assert instant.match("search YouTube and then email Anna", shortcuts=t) is None
    assert instant.load_shortcuts(tmp_path / "missing") == {}


def test_a_search_with_more_steps_goes_to_the_model(tmp_path):
    t = table(tmp_path)
    assert instant.match("search YouTube for MKBHD and open the first video", shortcuts=t) is None
    assert instant.match("search youtube for lofi, then play the first one", shortcuts=t) is None
    assert lines("search youtube for rock and roll", t)[-1].endswith('search_query=rock+and+roll\\n"')
