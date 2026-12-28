"""Rules that every page follows (specs/005-ui-pass/contracts/ui.md)."""

import re
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.messages import MESSAGES
from app.models import DEVELOPER, PROJECT_LEAD

VOID = {"input", "meta", "br", "link", "img", "hr"}


class Page(HTMLParser):
    """A page as a list of elements, each knowing its ancestors and the text inside it."""

    def __init__(self, response):
        super().__init__()
        self.elements, self._open = [], []
        self.html = response.get_data(as_text=True)
        self.feed(self.html)
        assert not self._open, f"unclosed: {[e['tag'] for e in self._open]}"

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        element = {"tag": tag, "attrs": attrs, "classes": (attrs.get("class") or "").split(),
                   "parents": list(self._open), "text": ""}
        self.elements.append(element)
        if tag not in VOID:
            self._open.append(element)

    def handle_endtag(self, tag):
        assert self._open and self._open[-1]["tag"] == tag, f"unexpected </{tag}>"
        self._open.pop()

    def handle_data(self, data):
        for element in self._open:
            element["text"] += data

    def find(self, tag=None, cls=None, inside=None, **attrs):
        return [
            e for e in self.elements
            if (tag is None or e["tag"] == tag) and (cls is None or cls in e["classes"])
            and (inside is None or inside in e["parents"])
            and all(e["attrs"].get(name) == value for name, value in attrs.items())
        ]

    def one(self, *args, **kwargs):
        found = self.find(*args, **kwargs)
        assert len(found) == 1, f"{args} {kwargs}: found {len(found)}"
        return found[0]


@pytest.fixture
def owner(make_user):
    return make_user(email="lead@example.edu", roles=(DEVELOPER, PROJECT_LEAD), display_name="Lee <i>Lead</i>")


@pytest.fixture
def project(owner, make_project):
    return make_project(owner, "Board")


@pytest.fixture
def owner_client(app, owner, login_as):
    app.config["PROPAGATE_EXCEPTIONS"] = False  # show the 500 page, as in production
    client = app.test_client()
    login_as(client, owner)
    return client


def _break_projects_query(monkeypatch):
    def boom(*args):
        raise SQLAlchemyError("db down")

    monkeypatch.setattr("app.dashboard.routes.list_visible_projects", boom)


SIGNED_IN_PAGES = {
    "landing": 200, "create project": 200, "project": 200, "add story": 200, "story": 200, "grant": 200,
    "400": 400, "403": 403, "404": 404, "500": 500,
}


@pytest.fixture
def open_page(owner_client, owner, project, make_story, make_user, make_member, make_invitation, login_as, monkeypatch):
    """Open any page in SIGNED_IN_PAGES, with something in every list."""
    make_member(project, make_user(email="sam@example.edu", display_name="Sam Developer"))
    make_invitation(project, "new@example.edu")
    base, story = f"/projects/{project.id}", make_story(project, "Log in", points=5)

    def _open(name):
        if name == "400":
            return owner_client.post(f"{base}/stories", data={"title": "No form token"})
        if name == "403":
            login_as(owner_client, owner, roles=[DEVELOPER])
            return owner_client.get("/projects/new")
        if name == "500":
            _break_projects_query(monkeypatch)
        return owner_client.get({
            "landing": "/", "500": "/", "create project": "/projects/new", "project": base,
            "add story": f"{base}/stories/new", "story": f"{base}/stories/{story.id}",
            "grant": "/roles/grant", "404": "/projects/999999",
        }[name])

    return _open


# --- US2: the same frame on every page ---------------------------------------------------------

@pytest.mark.parametrize("name", SIGNED_IN_PAGES)
def test_every_page_has_the_top_bar_when_signed_in(open_page, name):
    response = open_page(name)
    assert response.status_code == SIGNED_IN_PAGES[name]
    page = Page(response)
    bar = page.one("header", "topbar")
    assert page.one("a", "brand", inside=bar)["attrs"]["href"] == "/"
    assert page.one(cls="account", inside=bar)["text"].strip() == "Lee <i>Lead</i>"  # escaped, so it is text
    form = page.one("form", action="/logout")
    assert form["attrs"]["method"] == "post" and bar in form["parents"]
    assert page.one("input", inside=form, name="csrf_token")["attrs"]["value"]
    assert page.one("button", inside=form)["text"].strip() == "Sign out"


@pytest.mark.parametrize("name", SIGNED_IN_PAGES)
def test_every_page_has_one_title_and_clear_main_actions(open_page, name):
    page = Page(open_page(name))
    page.one("h1")
    for panel in page.find(cls="panel"):
        assert len(page.find(cls="main-action", inside=panel)) <= 1
    assert all(any("panel" in p["classes"] for p in e["parents"]) for e in page.find(cls="main-action"))


@pytest.mark.parametrize("name", SIGNED_IN_PAGES)
def test_nothing_unfinished_is_shown(open_page, name):
    page = Page(open_page(name))
    assert not [e for e in page.elements if "disabled" in e["attrs"] or e["attrs"].get("href") in ("#", "")]
    assert not re.search(r"coming soon|not available yet|isn't available", page.html, re.I)


def _assert_signed_out_bar(response):
    page = Page(response)
    assert page.one("a", "brand", inside=page.one("header", "topbar"))["attrs"]["href"] == "/"
    assert page.find(cls="account") == page.find("form", action="/logout") == []
    return page


def test_signed_out_pages_have_no_name_or_sign_out(client):
    page = _assert_signed_out_bar(client.get("/login"))
    panel = page.one(cls="panel")
    assert page.one(cls="main-action", inside=panel)["attrs"]["href"] == "/login/google"
    _assert_signed_out_bar(client.get("/nowhere"))


def test_top_bar_is_signed_out_after_signing_out_or_expiring(client, owner, login_as):
    login_as(client, owner)
    client.post("/logout")
    _assert_signed_out_bar(client.get("/login"))
    login_as(client, owner, login_at=datetime.now(timezone.utc) - timedelta(days=8))
    _assert_signed_out_bar(client.get("/nowhere"))  # expired, but not yet cleared by a guard
    client.get("/")
    _assert_signed_out_bar(client.get("/login"))


@pytest.mark.parametrize(
    "name,expected",
    [
        ("landing", []), ("404", []), ("create project", ["Projects"]), ("grant", ["Projects"]),
        ("project", ["Projects"]), ("add story", ["Projects", "Board"]), ("story", ["Projects", "Board"]),
    ],
)
def test_breadcrumbs(open_page, project, name, expected):
    page = Page(open_page(name))
    navs = page.find("nav", **{"aria-label": "Breadcrumb"})
    assert len(navs) == bool(expected)
    if expected:
        links = page.find("a", inside=navs[0])
        assert [link["text"] for link in links] == expected
        assert [link["attrs"]["href"] for link in links] == ["/", f"/projects/{project.id}"][: len(expected)]
        assert "Back to" not in page.html


# --- US3: forms and messages -------------------------------------------------------------------

@pytest.mark.parametrize(
    "name,fields",
    [
        ("create project", ["name", "description", "sprint_length_weeks"]),
        ("add story", ["title", "description", "points"]),
        ("grant", ["email"]),
        ("project", ["email"]),
    ],
)
def test_every_form_field_looks_the_same(open_page, name, fields):
    page = Page(open_page(name))
    controls = [e for e in page.elements
                if e["tag"] in ("input", "textarea", "select") and e["attrs"].get("type") != "hidden"]
    assert [e["attrs"]["name"] for e in controls] == fields
    for control in controls:
        wrapper = control["parents"][-1]
        assert "field" in wrapper["classes"]
        assert page.one("label", inside=wrapper)["attrs"]["for"] == control["attrs"]["id"]


@pytest.mark.parametrize("name,button", [("create project", "Create project"), ("add story", "Add story"),
                                         ("grant", "Grant Project Lead")])
def test_form_pages_have_one_main_button_that_submits(open_page, name, button):
    page = Page(open_page(name))
    main = page.one(cls="main-action")
    assert (main["tag"], main["attrs"]["type"], main["text"].strip()) == ("button", "submit", button)
    assert main["parents"][-1]["tag"] == "form"


def test_messages_have_their_own_style_and_are_announced(owner_client):
    with owner_client.session_transaction() as sess:
        sess["_flashes"] = [(MESSAGES[key][1], MESSAGES[key][0])
                            for key in ("story_created", "story_form_reused", "story_save_failed")]
    page = Page(owner_client.get("/"))
    status = page.one(role="status")
    shown = page.find(cls="flash", inside=status)
    assert [e["classes"][1] for e in shown] == ["flash-success", "flash-info", "flash-error"]
    assert [e["text"].strip() for e in shown] == [
        MESSAGES[key][0] for key in ("story_created", "story_form_reused", "story_save_failed")
    ]
    for kind, symbol in (("success", "✓"), ("info", "i"), ("error", "!")):  # not by color alone
        assert re.search(rf'\.flash-{kind}::before {{ content: "{symbol}";', page.html)


# --- The stylesheet ----------------------------------------------------------------------------

def test_styles_reach_the_page_unchanged(app, client):
    with app.open_resource("templates/_styles.css", "r") as file:
        assert file.read().strip() in client.get("/login").get_data(as_text=True)


@pytest.mark.parametrize("name", ["landing", "project", "add story", "story", "404"])
def test_every_class_has_a_style(app, open_page, name):
    with app.open_resource("templates/_styles.css", "r") as file:
        styled = set(re.findall(r"\.([a-z][\w-]*)", file.read()))
    used = {cls for e in Page(open_page(name)).elements for cls in e["classes"]}
    assert used <= styled
