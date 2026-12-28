import re
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from flask import url_for
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.messages import message_text
from app.models import ADMINISTRATOR, DEVELOPER, PROJECT_LEAD, Project
from tests.conftest import same_page

VALID = {"name": "Sprint Board", "description": "Plan work", "sprint_length_weeks": "2"}


@pytest.fixture
def lead(make_user):
    return make_user(email="lead@example.edu", roles=(DEVELOPER, PROJECT_LEAD), display_name="Lee Lead")


@pytest.fixture
def lead_client(client, lead, login_as):
    login_as(client, lead)
    return client


def _post(client, **overrides):
    return client.post("/projects", data={**VALID, **overrides})


def _html(response):
    return response.get_data(as_text=True).replace("&#39;", "'")


def _tag(html, element_id):
    """The opening tag of the element with ``element_id``."""
    return re.search(rf'<[^>]*\bid="{element_id}"[^>]*>', html).group(0)


# --- US1: create a project ---------------------------------------------------------------------

def test_endpoint_paths(app):
    with app.test_request_context():
        assert url_for("projects.new") == "/projects/new"
        assert url_for("projects.create") == "/projects"
        assert url_for("projects.show", project_id=7) == "/projects/7"


def test_form_shows_empty_fields(lead_client):
    response = lead_client.get("/projects/new")
    html = _html(response)
    assert response.status_code == 200
    for field in ("name", "description", "sprint_length_weeks", "csrf_token"):
        assert f'name="{field}"' in html
    assert 'value=""' in _tag(html, "sprint_length_weeks")
    assert "maxlength" not in html  # browsers would silently cut pasted text
    assert "github" not in html.lower()


def test_valid_project_opens_its_page_with_a_message(lead_client, lead):
    response = _post(lead_client)
    project = db.session.query(Project).one()
    assert project.owner_user_id == lead.id
    assert response.status_code == 302 and response.headers["Location"].endswith(f"/projects/{project.id}")
    html = _html(lead_client.get(response.headers["Location"]))
    assert message_text("project_created") in html and "Sprint Board" in html


@pytest.mark.parametrize(
    "field,value,key",
    [
        ("name", "   ", "project_name_required"),
        ("name", "x" * 101, "project_name_too_long"),
        ("description", "x" * 1001, "project_description_too_long"),
        ("sprint_length_weeks", "", "project_sprint_length_invalid"),
        ("sprint_length_weeks", "53", "project_sprint_length_invalid"),
    ],
)
def test_invalid_field_is_explained_next_to_it(lead_client, field, value, key):
    response = _post(lead_client, **{field: value})
    html = _html(response)
    assert response.status_code == 200
    tag = _tag(html, field)
    assert 'aria-invalid="true"' in tag and f"{field}-error" in tag
    assert re.search(rf'id="{field}-error"[^>]*>\s*{re.escape(message_text(key))}', html)
    assert html.count('aria-invalid="true"') == 1
    assert db.session.query(Project).count() == 0


def test_rejected_form_keeps_what_was_typed(lead_client):
    html = _html(_post(lead_client, name="  My name ", description="\n  First\nSecond ", sprint_length_weeks="1.5"))
    assert 'value="  My name "' in _tag(html, "name")
    assert 'value="1.5"' in _tag(html, "sprint_length_weeks")
    # Browsers drop one newline straight after <textarea>, so the template adds one.
    assert "\n\n  First\nSecond </textarea>" in html


def test_all_field_errors_are_shown_together(lead_client):
    html = _html(_post(lead_client, name="", description="x" * 1001, sprint_length_weeks="0"))
    assert html.count('aria-invalid="true"') == 3


def test_missing_fields_are_treated_as_empty(lead_client):
    response = lead_client.post("/projects", data={})
    assert response.status_code == 200
    assert message_text("project_name_required") in _html(response)


def test_taken_name_links_to_the_existing_project(lead_client, lead, make_project):
    existing = make_project(lead, "Sprint Board")
    html = _html(_post(lead_client, name="sprint board"))
    assert message_text("project_name_taken") in html
    assert f'href="/projects/{existing.id}"' in html
    assert db.session.query(Project).count() == 1


def test_submitting_twice_creates_one_project(lead_client):
    assert _post(lead_client).status_code == 302
    assert _post(lead_client).status_code == 200
    assert db.session.query(Project).count() == 1


def test_owner_cannot_be_chosen_in_the_form(lead_client, lead, make_user):
    other = make_user(email="other@example.edu")
    _post(lead_client, owner_user_id=str(other.id))
    assert db.session.query(Project).one().owner_user_id == lead.id


def test_save_failure_keeps_the_form(lead_client, monkeypatch):
    def boom():
        raise SQLAlchemyError("db down")

    monkeypatch.setattr(db.session, "commit", boom)
    response = _post(lead_client)
    html = _html(response)
    assert response.status_code == 200
    assert message_text("project_save_failed") in html
    assert 'value="Sprint Board"' in html and "Plan work" in html


def test_project_page_shows_every_detail(lead_client, lead, make_project):
    project = make_project(
        lead, description="First line\nSecond line", sprint_length_weeks=3,
        created_at=datetime(2026, 12, 5, 23, 30, tzinfo=timezone.utc),
    )
    html = _html(lead_client.get(f"/projects/{project.id}"))
    for text in ("Sprint Board", "First line\nSecond line", "3 weeks", "Lee Lead", "5 December 2026 (UTC)"):
        assert text in html
    assert 'href="/"' in html


def test_project_page_without_description_and_one_week(lead_client, lead, make_project):
    html = _html(lead_client.get(f"/projects/{make_project(lead, sprint_length_weeks=1).id}"))
    assert "1 week" in html and "1 weeks" not in html
    assert "None" not in html


def test_project_text_is_escaped(lead_client, lead, make_project):
    project = make_project(lead, name="<b>Test</b>", description="<script>x</script>")
    html = _html(lead_client.get(f"/projects/{project.id}"))
    assert "&lt;b&gt;Test&lt;/b&gt;" in html and "&lt;script&gt;" in html
    assert "<b>Test" not in html and "<script>" not in html


# --- US2: projects are private to their owner --------------------------------------------------

@pytest.mark.parametrize("roles", [(DEVELOPER,), (DEVELOPER, PROJECT_LEAD), (ADMINISTRATOR, DEVELOPER)])
def test_other_peoples_projects_look_missing(client, lead, make_user, make_project, login_as, roles):
    project = make_project(lead)
    login_as(client, make_user(email="other@example.edu", roles=roles))
    hidden, missing = client.get(f"/projects/{project.id}"), client.get(f"/projects/{project.id + 1}")
    assert hidden.status_code == missing.status_code == 404
    assert same_page(hidden, missing)


@pytest.mark.parametrize("project_id", ["abc", "0", "-1", "2147483648", "9" * 30])
def test_impossible_ids_are_not_found(lead_client, project_id):
    assert lead_client.get(f"/projects/{project_id}").status_code == 404


def test_owner_without_lead_can_still_open_their_project(client, make_user, make_project, login_as):
    former_lead = make_user(roles=(DEVELOPER,))
    project = make_project(former_lead)
    login_as(client, former_lead)
    assert client.get(f"/projects/{project.id}").status_code == 200


# --- US3: only Project Leads can create --------------------------------------------------------

@pytest.mark.parametrize("roles", [(DEVELOPER,), (ADMINISTRATOR, DEVELOPER)])
def test_users_without_lead_cannot_create(client, make_user, login_as, roles):
    login_as(client, make_user(roles=roles))
    assert client.get("/projects/new").status_code == 403
    assert _post(client).status_code == 403
    assert db.session.query(Project).count() == 0


def test_role_granted_after_login_needs_a_new_login(client, make_user, login_as):
    user = make_user(roles=(DEVELOPER, PROJECT_LEAD))
    login_as(client, user, roles=[DEVELOPER])  # the session was started before the grant
    assert client.get("/projects/new").status_code == 403
    login_as(client, user)
    assert client.get("/projects/new").status_code == 200


def test_anonymous_is_redirected_to_login(client, lead, make_project):
    project = make_project(lead, "Private name")
    for response in (client.get("/projects/new"), client.get(f"/projects/{project.id}"), _post(client)):
        assert response.status_code == 302 and response.headers["Location"].endswith("/login")
        assert "Private name" not in _html(response)
    assert db.session.query(Project).count() == 1


def test_expired_session_saves_nothing(client, lead, login_as):
    login_as(client, lead, login_at=datetime.now(timezone.utc) - timedelta(days=7, seconds=1))
    response = _post(client)
    assert response.status_code == 302 and response.headers["Location"].endswith("/login")
    assert message_text("session_expired") in _html(client.get("/login"))
    assert db.session.query(Project).count() == 0


def test_post_without_csrf_token_is_rejected(csrf_app, lead, login_as):
    client = csrf_app.test_client()
    login_as(client, lead)
    assert _post(client).status_code == 400
    assert db.session.query(Project).count() == 0


# --- 003 Add Stories: the stories section ------------------------------------------------------

def _listed(html):
    """The text of each listed story, without tags or repeated spaces."""
    section = re.search(r'<ul class="stories">(.*?)</ul>', html, re.S).group(1)
    return [" ".join(re.sub(r"<[^>]+>", "", item).split()) for item in re.findall(r"<li>(.*?)</li>", section, re.S)]


def test_project_page_lists_its_stories_newest_first(lead_client, lead, make_project, make_story):
    project, other = make_project(lead), make_project(lead, "Other")
    now = datetime(2026, 12, 28, tzinfo=timezone.utc)
    make_story(project, "Second", points=1, created_at=now)
    make_story(project, "First", created_at=now - timedelta(days=1))
    make_story(project, "Third", points=5, created_at=now + timedelta(days=1))
    make_story(other, "Elsewhere", points=8)
    html = _html(lead_client.get(f"/projects/{project.id}"))
    assert _listed(html) == ["Third 5 points", "Second 1 point", "First Not estimated"]
    assert "Elsewhere" not in html


def test_project_page_links_to_the_story_form(lead_client, lead, make_project, make_story):
    project = make_project(lead)
    link = f'href="/projects/{project.id}/stories/new">Add story</a>'
    assert link in _html(lead_client.get(f"/projects/{project.id}"))
    make_story(project)
    assert link in _html(lead_client.get(f"/projects/{project.id}"))


def test_listed_titles_are_escaped(lead_client, lead, make_project, make_story):
    project = make_project(lead)
    make_story(project, "<b>Test</b>")
    html = _html(lead_client.get(f"/projects/{project.id}"))
    assert "&lt;b&gt;Test&lt;/b&gt;" in html and "<b>Test" not in html


def test_story_is_still_listed_after_logging_back_in(lead_client, lead, make_project, login_as):
    project = make_project(lead)
    lead_client.post(f"/projects/{project.id}/stories", data={"title": "Log in", "form_token": str(uuid.uuid4())})
    lead_client.post("/logout")
    assert lead_client.get(f"/projects/{project.id}").status_code == 302
    login_as(lead_client, lead)
    assert _listed(_html(lead_client.get(f"/projects/{project.id}"))) == ["Log in Not estimated"]


def test_each_listed_title_opens_its_story(lead_client, lead, make_project, make_story):
    project = make_project(lead)
    stories = [make_story(project, "Log in"), make_story(project, "Log out")]
    html = _html(lead_client.get(f"/projects/{project.id}"))
    for story in stories:
        assert f'<a href="/projects/{project.id}/stories/{story.id}">{story.title}</a>' in html
    assert "There are no stories yet." not in html


def test_project_without_stories_says_so(lead_client, lead, make_project):
    html = _html(lead_client.get(f"/projects/{make_project(lead).id}"))
    assert "There are no stories yet." in html and "Add story" in html


# --- 004 Email Invites: the people section -----------------------------------------------------

def test_owner_sees_an_invite_form(lead_client, lead, make_project):
    project = make_project(lead)
    html = _html(lead_client.get(f"/projects/{project.id}"))
    assert f'action="/projects/{project.id}/invitations"' in html and 'name="csrf_token"' in html
    assert 'value=""' in _tag(html, "email") and "aria-invalid" not in _tag(html, "email")
    assert "No developers yet." in html and "Pending invitations" not in html
    assert "isn't available yet" not in html


def test_owner_sees_people_and_pending_invitations(
    lead_client, lead, make_user, make_project, make_member, make_invitation
):
    project, other = make_project(lead), make_project(lead, "Other")
    make_member(project, make_user(email="sam@example.edu", display_name="<b>Sam</b>"))
    make_member(other, make_user(email="elsewhere@example.edu", display_name="Elsewhere"))
    invitation = make_invitation(project, "new@example.edu")
    make_invitation(other, "hidden@example.edu")
    html = _html(lead_client.get(f"/projects/{project.id}"))
    assert "&lt;b&gt;Sam&lt;/b&gt;" in html and "<b>Sam" not in html and "sam@example.edu" in html
    assert "Pending invitations" in html and "new@example.edu" in html
    assert f'action="/projects/{project.id}/invitations/{invitation.id}/send"' in html
    assert 'aria-label="Send again to new@example.edu"' in html
    assert "No developers yet." not in html and "Elsewhere" not in html and "hidden@example.edu" not in html


@pytest.fixture
def sam(make_user):
    return make_user(email="sam@example.edu", display_name="Sam Developer")


def test_developer_sees_the_project_but_nothing_private(
    client, lead, sam, make_user, make_project, make_member, make_invitation, make_story, login_as
):
    project = make_project(lead, description="Plan work")
    make_member(project, sam)
    make_member(project, make_user(email="amy@example.edu", display_name="Amy Developer"))
    make_invitation(project, "new@example.edu")
    make_story(project, "Log in")
    login_as(client, sam)
    welcome = _html(client.get(f"/projects/{project.id}"))
    assert "@example.edu" not in welcome and "Pending" not in welcome
    html = _html(client.get(f"/projects/{project.id}"))  # the welcome pop-up is shown only once
    for text in ("Plan work", "Lee Lead", "Log in", "Add story", "Sam Developer", "Amy Developer"):
        assert text in html
    assert "@example.edu" not in html and "Pending" not in html
    main = html[html.index("<main"):html.index("</main>")]  # the top bar has a sign-out form
    assert "<form" not in main and "<button" not in main and "<input" not in main


def test_developer_on_another_project_sees_not_found(client, lead, sam, make_project, make_member, login_as):
    project = make_project(lead)
    make_member(make_project(lead, "Other"), sam)
    login_as(client, sam)
    hidden, missing = client.get(f"/projects/{project.id}"), client.get("/projects/999999")
    assert hidden.status_code == 404 and same_page(hidden, missing)


def test_owner_can_cancel_and_remove_from_the_page(lead_client, lead, sam, make_project, make_member, make_invitation):
    project = make_project(lead)
    make_member(project, sam)
    invitation = make_invitation(project, "new@example.edu")
    html = _html(lead_client.get(f"/projects/{project.id}"))
    assert f'action="/projects/{project.id}/invitations/{invitation.id}/cancel"' in html
    assert 'aria-label="Cancel the invitation to new@example.edu"' in html
    assert f'action="/projects/{project.id}/developers/{sam.id}/remove"' in html
    assert 'aria-label="Remove Sam Developer from the project"' in html


def _developers(html):
    """The names listed under the Developers heading."""
    section = re.search(r"<h3>Developers</h3>\s*<ul[^>]*>(.*?)</ul>", html, re.S).group(1)
    return [re.search(r'class="person">([^<]*)', item).group(1).strip()
            for item in re.findall(r"<li>(.*?)</li>", section, re.S)]


def test_new_developer_is_welcomed_once_per_project(client, lead, sam, make_project, make_member, login_as):
    first, second = make_project(lead, "<b>First</b>"), make_project(lead, "Second")
    make_member(first, sam)
    make_member(second, sam)
    login_as(client, sam)
    html = _html(client.get(f"/projects/{first.id}"))
    popup = re.search(r"<dialog open[^>]*>(.*?)</dialog>", html, re.S).group(1)
    assert "You're joining &lt;b&gt;First&lt;/b&gt;" in popup and "Lee Lead added you" in popup
    assert '<form method="dialog">' in popup  # closes without JavaScript
    assert "<dialog" not in _html(client.get(f"/projects/{first.id}"))
    assert "<dialog" in _html(client.get(f"/projects/{second.id}"))


def test_owner_is_not_welcomed_and_does_not_use_up_the_welcome(
    app, lead_client, lead, sam, make_project, make_member, login_as
):
    project = make_project(lead)
    make_member(project, sam)
    assert "<dialog" not in _html(lead_client.get(f"/projects/{project.id}"))
    sam_client = app.test_client()
    login_as(sam_client, sam)
    sam_client.head(f"/projects/{project.id}")  # not a visit
    assert "<dialog" in _html(sam_client.get(f"/projects/{project.id}"))


def test_page_still_opens_if_the_welcome_cannot_be_saved(
    client, lead, sam, make_project, make_member, login_as, monkeypatch
):
    project = make_project(lead)
    make_member(project, sam)
    login_as(client, sam)

    def boom():
        raise SQLAlchemyError("db down")

    monkeypatch.setattr(db.session, "commit", boom)
    response = client.get(f"/projects/{project.id}")
    assert response.status_code == 200 and "<dialog" not in _html(response)


def test_owner_sees_who_joined_under_developers(lead_client, lead, sam, make_project, make_member):
    project = make_project(lead)
    make_member(project, sam)
    assert _developers(_html(lead_client.get(f"/projects/{project.id}"))) == ["Sam Developer"]


# --- 005 UI Pass -------------------------------------------------------------------------------

def _classes(html, text):
    """The classes of the link or button showing ``text``."""
    return (re.search(rf'<(?:a|button)\b([^>]*)>\s*{re.escape(text)}\s*</', html).group(1).partition('class="')[2]
            .partition('"')[0].split())


@pytest.mark.parametrize("viewer", ["owner", "developer"])
def test_project_page_layout(client, lead, sam, make_project, make_member, make_invitation, make_story, login_as, viewer):
    project = make_project(lead)
    make_member(project, sam)
    make_invitation(project, "new@example.edu")
    make_story(project, "Sized", points=5)
    make_story(project, "Unsized")
    login_as(client, lead if viewer == "owner" else sam)
    client.get(f"/projects/{project.id}")  # the pop-up has a main action of its own
    html = _html(client.get(f"/projects/{project.id}"))
    assert re.findall(r"<h2>(.*?)</h2>", html) == ["Stories", "Details", "People"]
    assert html.count("main-action\"") == 1 and "main-action" in _classes(html, "Add story")
    assert '<span class="points">5 points</span>' in html
    assert '<span class="points none">Not estimated</span>' in html
    if viewer == "owner":
        assert "danger" in _classes(html, "Remove") and "danger" in _classes(html, "Cancel")
        assert _classes(html, "Send again") == _classes(html, "Send invitation") == []


def test_empty_messages_are_inside_their_panels(lead_client, lead, make_project):
    html = _html(lead_client.get(f"/projects/{make_project(lead).id}"))
    stories, _, people = (section.partition("</section>")[0] for section in html.split("<h2>")[1:])
    assert "There are no stories yet." in stories and "No developers yet." in people
