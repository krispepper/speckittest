import re
import uuid
from datetime import datetime, timezone

import pytest
from flask import url_for
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.messages import message_text
from app.models import ADMINISTRATOR, DEVELOPER, PROJECT_LEAD, Story
from tests.conftest import same_page

VALID = {"title": "Log in", "description": "With Google", "points": "5"}


@pytest.fixture
def owner(make_user):
    return make_user(email="lead@example.edu", roles=(DEVELOPER, PROJECT_LEAD), display_name="Lee Lead")


@pytest.fixture
def project(owner, make_project):
    return make_project(owner, "Sprint Board")


@pytest.fixture
def owner_client(client, owner, login_as):
    login_as(client, owner)
    return client


def _stories_url(project):
    return f"/projects/{project.id}/stories"


def _post(client, project, **overrides):
    data = {**VALID, "form_token": str(uuid.uuid4()), **overrides}
    return client.post(_stories_url(project), data={k: v for k, v in data.items() if v is not None})


def _html(response):
    return response.get_data(as_text=True).replace("&#39;", "'")


def _tag(html, element_id):
    """The opening tag of the element with ``element_id``."""
    return re.search(rf'<[^>]*\bid="{element_id}"[^>]*>', html).group(0)


def _form_token(html):
    return re.search(r'name="form_token" value="([^"]+)"', html).group(1)


def _options(html):
    """(value, is selected, text) of every points option."""
    found = re.findall(r'<option value="([^"]*)"( selected)?>([^<]*)</option>', html)
    return [(value, bool(selected), text) for value, selected, text in found]


def _count():
    return db.session.query(Story).count()


# --- US1: create a story -----------------------------------------------------------------------

def test_create_endpoint_paths(app):
    with app.test_request_context():
        assert url_for("stories.new", project_id=7) == "/projects/7/stories/new"
        assert url_for("stories.create", project_id=7) == "/projects/7/stories"


def test_form_shows_empty_fields(owner_client, project):
    response = owner_client.get(f"{_stories_url(project)}/new")
    html = _html(response)
    assert response.status_code == 200
    assert "Sprint Board" in re.search(r"<h1>(.*?)</h1>", html).group(1)
    for field in ("title", "description", "points", "csrf_token"):
        assert f'name="{field}"' in html
    assert [value for value, _, _ in _options(html)] == ["", "1", "2", "3", "5", "8", "13", "21"]
    assert [option for option in _options(html) if option[1]] == [("", True, "Not estimated")]
    assert "maxlength" not in html  # browsers would silently cut pasted text
    assert f'action="{_stories_url(project)}"' in html and f'href="/projects/{project.id}"' in html
    assert re.search(r'<button[^>]* type="submit">Add story</button>', html)


def test_each_form_has_its_own_token(owner_client, project):
    tokens = {_form_token(_html(owner_client.get(f"{_stories_url(project)}/new"))) for _ in range(2)}
    assert len(tokens) == 2 and all(uuid.UUID(token) for token in tokens)


def test_valid_story_returns_to_the_project_with_a_message(owner_client, project, owner):
    response = _post(owner_client, project)
    story = db.session.query(Story).one()
    assert (story.title, story.description, story.points) == ("Log in", "With Google", 5)
    assert (story.project_id, story.creator_user_id) == (project.id, owner.id)
    assert response.status_code == 302 and response.headers["Location"].endswith(f"/projects/{project.id}")
    html = _html(owner_client.get(response.headers["Location"]))
    assert message_text("story_created") in html and "Log in" in html


@pytest.mark.parametrize(
    "field,value,key",
    [
        ("title", "   ", "story_title_required"),
        ("title", "x" * 201, "story_title_too_long"),
        ("description", "x" * 5001, "story_description_too_long"),
        ("points", "4", "story_points_invalid"),
    ],
)
def test_invalid_field_is_explained_next_to_it(owner_client, project, field, value, key):
    response = _post(owner_client, project, **{field: value})
    html = _html(response)
    assert response.status_code == 200
    tag = _tag(html, field)
    assert 'aria-invalid="true"' in tag and f"{field}-error" in tag
    assert re.search(rf'id="{field}-error"[^>]*>\s*{re.escape(message_text(key))}', html)
    assert html.count('aria-invalid="true"') == 1
    assert _count() == 0


def test_rejected_form_keeps_what_was_typed(owner_client, project):
    token = str(uuid.uuid4())
    html = _html(_post(owner_client, project, title="  ", description="\n  First\nSecond ", points="8", form_token=token))
    assert 'value="  "' in _tag(html, "title")
    # Browsers drop one newline straight after <textarea>, so the template adds one.
    assert "\n\n  First\nSecond </textarea>" in html
    assert [option for option in _options(html) if option[1]] == [("8", True, "8")]
    assert _form_token(html) == token


def test_all_field_errors_are_shown_together(owner_client, project):
    html = _html(_post(owner_client, project, title="", description="x" * 5001, points="4"))
    assert html.count('aria-invalid="true"') == 3


def test_missing_fields_are_treated_as_empty(owner_client, project):
    html = _html(_post(owner_client, project, title=None, description=None, points=None))
    assert message_text("story_title_required") in html and html.count('aria-invalid="true"') == 1


def test_submitting_twice_creates_one_story(owner_client, project):
    token = str(uuid.uuid4())
    for _ in range(2):
        response = _post(owner_client, project, form_token=token)
        assert response.status_code == 302 and response.headers["Location"].endswith(f"/projects/{project.id}")
    assert _count() == 1


def test_reused_form_with_new_content_can_be_submitted_again(owner_client, project):
    token = str(uuid.uuid4())
    _post(owner_client, project, form_token=token)
    response = _post(owner_client, project, title="Log out", points="", form_token=token)
    html = _html(response)
    assert response.status_code == 200 and message_text("story_form_reused") in html
    assert 'value="Log out"' in _tag(html, "title") and "With Google" in html
    assert _count() == 1
    assert _form_token(html) != token
    assert _post(owner_client, project, title="Log out", points="", form_token=_form_token(html)).status_code == 302
    assert {story.title for story in db.session.query(Story)} == {"Log in", "Log out"}


@pytest.mark.parametrize("token", [None, "", "not-a-token"])
def test_bad_form_token_is_rejected(owner_client, project, token):
    assert _post(owner_client, project, form_token=token).status_code == 400
    assert _count() == 0


def test_creator_and_project_cannot_be_chosen_in_the_form(owner_client, project, owner, make_user, make_project):
    other = make_user(email="other@example.edu")
    _post(owner_client, project, creator_user_id=str(other.id), project_id=str(make_project(other).id))
    story = db.session.query(Story).one()
    assert (story.project_id, story.creator_user_id) == (project.id, owner.id)


def test_save_failure_keeps_the_form(owner_client, project, monkeypatch):
    def boom():
        raise SQLAlchemyError("db down")

    monkeypatch.setattr(db.session, "commit", boom)
    token = str(uuid.uuid4())
    response = _post(owner_client, project, form_token=token)
    html = _html(response)
    assert response.status_code == 200 and message_text("story_save_failed") in html
    assert 'value="Log in"' in _tag(html, "title") and "With Google" in html
    assert _form_token(html) == token


def test_owner_without_lead_can_still_add_a_story(client, make_user, make_project, login_as):
    former_lead = make_user(roles=(DEVELOPER,))
    project = make_project(former_lead)
    login_as(client, former_lead)
    assert client.get(f"{_stories_url(project)}/new").status_code == 200
    assert _post(client, project).status_code == 302
    assert _count() == 1


# --- US2: view a story -------------------------------------------------------------------------

def test_story_page_shows_every_detail(owner_client, project, make_user, make_story):
    creator = make_user(email="sam@example.edu", display_name="Sam Creator")
    story = make_story(
        project, "Log in", "First line\nSecond line", 5, creator,
        created_at=datetime(2026, 12, 5, 23, 30, tzinfo=timezone.utc),
    )
    response = owner_client.get(f"{_stories_url(project)}/{story.id}")
    html = _html(response)
    assert response.status_code == 200
    for text in ("Log in", "First line\nSecond line", "5 points", "Sam Creator", "5 December 2026 (UTC)"):
        assert text in html
    assert f'<a href="/projects/{project.id}">Sprint Board</a>' in html
    assert str(story.form_token) not in html


def test_story_page_without_description_or_points(owner_client, project, make_story):
    html = _html(owner_client.get(f"{_stories_url(project)}/{make_story(project).id}"))
    assert "Not estimated" in html and "None" not in html and 'class="user-text"' not in html


def test_story_text_is_escaped(owner_client, project, make_story):
    story = make_story(project, "<b>Test</b>", "<script>x</script>")
    html = _html(owner_client.get(f"{_stories_url(project)}/{story.id}"))
    assert "&lt;b&gt;Test&lt;/b&gt;" in html and "&lt;script&gt;" in html
    assert "<b>Test" not in html and "<script>" not in html


def test_story_under_another_project_is_not_found(owner_client, project, owner, make_project, make_story):
    story, other = make_story(project), make_project(owner, "Other")
    assert owner_client.get(f"{_stories_url(other)}/{story.id}").status_code == 404


@pytest.mark.parametrize("story_id", ["abc", "0", "999", "2147483648"])
def test_missing_or_impossible_story_is_not_found(owner_client, project, story_id):
    assert owner_client.get(f"{_stories_url(project)}/{story_id}").status_code == 404


# --- US3: stories are private to the project ---------------------------------------------------

@pytest.mark.parametrize("roles", [(DEVELOPER,), (DEVELOPER, PROJECT_LEAD), (ADMINISTRATOR, DEVELOPER)])
def test_other_peoples_stories_look_missing(client, project, make_user, make_story, login_as, roles):
    story = make_story(project)
    login_as(client, make_user(email="other@example.edu", roles=roles))
    missing = client.get("/projects/999999")
    assert missing.status_code == 404
    responses = [
        client.get(f"{_stories_url(project)}/new"),
        client.get(f"{_stories_url(project)}/{story.id}"),
        _post(client, project),
        _post(client, project, title="", points="4"),
        _post(client, project, form_token=None),
        client.get("/projects/999999/stories/new"),
        client.post("/projects/999999/stories", data=VALID),
    ]
    for response in responses:
        assert response.status_code == 404 and same_page(response, missing)
    assert _count() == 1


def test_anonymous_is_redirected_to_login(client, project, make_story):
    story = make_story(project, "Private title")
    for response in (
        client.get(f"{_stories_url(project)}/new"),
        client.get(f"{_stories_url(project)}/{story.id}"),
        _post(client, project),
    ):
        assert response.status_code == 302 and response.headers["Location"].endswith("/login")
        assert "Private title" not in _html(response) and "Sprint Board" not in _html(response)
    assert _count() == 1


# --- 004 Email Invites: developers on the project ----------------------------------------------

def test_developer_can_open_and_add_stories(client, project, owner, make_user, make_member, make_story, login_as):
    sam, story = make_user(email="sam@example.edu", display_name="Sam Developer"), make_story(project, "Existing")
    make_member(project, sam)
    login_as(client, sam)
    assert client.get(f"{_stories_url(project)}/{story.id}").status_code == 200
    assert client.get(f"{_stories_url(project)}/new").status_code == 200
    assert _post(client, project, title="From Sam").status_code == 302
    added = db.session.query(Story).filter_by(title="From Sam").one()
    assert added.creator_user_id == sam.id
    login_as(client, owner)
    assert "Sam Developer" in _html(client.get(f"{_stories_url(project)}/{added.id}"))


def test_developer_on_another_project_cannot_reach_stories(
    client, project, owner, make_user, make_project, make_member, make_story, login_as
):
    sam, story = make_user(email="sam@example.edu"), make_story(project)
    make_member(make_project(owner, "Other"), sam)
    login_as(client, sam)
    for response in (
        client.get(f"{_stories_url(project)}/{story.id}"),
        client.get(f"{_stories_url(project)}/new"),
        _post(client, project),
    ):
        assert response.status_code == 404
    assert _count() == 1
