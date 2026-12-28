import logging
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import Story
from app.services import story_service
from app.services.story_service import (
    CreateStatus,
    create_story,
    get_project_story,
    list_project_stories,
)


@pytest.fixture
def project(make_user, make_project):
    return make_project(make_user(email="lead@example.edu"))


def _create(project, title="Log in", description="", points="", token=None, user_id=None):
    return create_story(
        user_id or project.owner_user_id, project.id, token or uuid.uuid4(), title, description, points
    )


def _count():
    return db.session.query(Story).count()


# --- create_story: saving and validation -------------------------------------------------------

def test_valid_story_is_saved_trimmed(project):
    result = _create(project, "  Log in ", "  With Google\r\n  or not  ", " 5 ")
    assert result.status is CreateStatus.CREATED and result.errors == {}
    story = db.session.get(Story, result.story_id)
    assert (story.title, story.description, story.points) == ("Log in", "With Google\n  or not", 5)
    assert (story.project_id, story.creator_user_id) == (project.id, project.owner_user_id)


@pytest.mark.parametrize("empty", ["", "   ", "\r\n", None])
def test_empty_optional_fields_are_stored_as_null(project, empty):
    story = db.session.get(Story, _create(project, description=empty, points=empty).story_id)
    assert story.description is None and story.points is None


@pytest.mark.parametrize(
    "fields",
    [
        {"title": "x"},
        {"title": " " + "x" * 200 + " "},
        {"description": "x" * 5000},
        {"description": "x" * 2499 + "\r\n" + "x" * 2500},  # 5,000 once the line break counts as one
        *({"points": str(points)} for points in (1, 2, 3, 5, 8, 13, 21)),
    ],
)
def test_values_at_the_limits_are_accepted(project, fields):
    assert _create(project, **fields).status is CreateStatus.CREATED


@pytest.mark.parametrize(
    "fields,errors",
    [
        ({"title": ""}, {"title": "story_title_required"}),
        ({"title": None}, {"title": "story_title_required"}),
        ({"title": "   "}, {"title": "story_title_required"}),
        ({"title": "x" * 201}, {"title": "story_title_too_long"}),
        ({"description": "x" * 5001}, {"description": "story_description_too_long"}),
        *(
            ({"points": value}, {"points": "story_points_invalid"})
            for value in ("0", "4", "22", "-1", "1.5", "05", "+5", "abc", "٣", "5" * 5000)
        ),
        (
            {"title": "", "description": "x" * 5001, "points": "4"},
            {
                "title": "story_title_required",
                "description": "story_description_too_long",
                "points": "story_points_invalid",
            },
        ),
    ],
)
def test_invalid_fields_are_rejected(project, fields, errors):
    result = _create(project, **fields)
    assert result.status is CreateStatus.INVALID and result.errors == errors
    assert _count() == 0


# --- create_story: the same form submitted again -----------------------------------------------

@pytest.fixture(params=["seen by the check", "saved between check and insert"])
def timing(request, monkeypatch):
    """Run a repeat test twice: the first story is found up front, or only after the insert fails."""
    if request.param == "saved between check and insert":
        real_find, calls = story_service._find_by_form, []

        def miss_second_call(*args):  # call 1 is the first submission; call 2 is the repeat's check
            calls.append(args)
            return None if len(calls) == 2 else real_find(*args)

        monkeypatch.setattr(story_service, "_find_by_form", miss_second_call)


def test_repeat_with_same_content_returns_the_first_story(project, timing):
    token = uuid.uuid4()
    first = _create(project, "Log in", "a\r\nb", "5", token)
    again = _create(project, " Log in ", "a\nb", "5", token)
    assert again.status is CreateStatus.CREATED and again.story_id == first.story_id
    assert _count() == 1


@pytest.mark.parametrize("change", [{"title": "Log out"}, {"description": "New"}, {"points": "8"}, {"points": ""}])
def test_repeat_with_different_content_is_not_saved(project, timing, change):
    values = {"title": "Log in", "description": "Old", "points": "5", "token": uuid.uuid4()}
    _create(project, **values)
    result = _create(project, **{**values, **change})
    assert result.status is CreateStatus.FORM_REUSED and result.story_id is None
    story = db.session.query(Story).one()
    assert (story.title, story.description, story.points) == ("Log in", "Old", 5)


def test_new_form_with_same_content_adds_another_story(project):
    assert _create(project).story_id != _create(project).story_id
    assert _count() == 2


# --- create_story: access and failures ---------------------------------------------------------

@pytest.mark.parametrize("title", ["Log in", ""])
def test_hidden_or_missing_project_is_not_found(project, make_user, title):
    other = make_user(email="other@example.edu")
    assert _create(project, title, user_id=other.id).status is CreateStatus.NOT_FOUND
    missing = create_story(project.owner_user_id, project.id + 1, uuid.uuid4(), title, "", "")
    assert missing.status is CreateStatus.NOT_FOUND and missing.errors == {}
    assert _count() == 0


def _boom(error):
    def raise_error(*args, **kwargs):
        raise error
    return raise_error


def test_database_error_fails_cleanly(project, monkeypatch, caplog):
    monkeypatch.setattr(db.session, "commit", _boom(SQLAlchemyError("db down")))
    with caplog.at_level(logging.INFO, logger="app"):
        result = _create(project, "Secret title", "Secret description")
    assert result.status is CreateStatus.FAILED and result.story_id is None
    assert _count() == 0
    assert "story_create_failed" in caplog.text and "Secret" not in caplog.text


def test_integrity_error_that_is_not_a_repeat_fails(project, monkeypatch):
    monkeypatch.setattr(db.session, "commit", _boom(IntegrityError("x", {}, Exception())))
    assert _create(project).status is CreateStatus.FAILED
    assert _count() == 0


def test_database_down_while_looking_for_a_repeat_fails(project, monkeypatch):
    real_find, calls = story_service._find_by_form, []

    def fail_second_call(*args):
        calls.append(args)
        if len(calls) == 2:
            raise SQLAlchemyError("db down")
        return real_find(*args)

    monkeypatch.setattr(story_service, "_find_by_form", fail_second_call)
    monkeypatch.setattr(db.session, "commit", _boom(IntegrityError("x", {}, Exception())))
    assert _create(project).status is CreateStatus.FAILED


def test_creation_is_logged_once_without_story_text(project, caplog):
    token = uuid.uuid4()
    with caplog.at_level(logging.INFO, logger="app"):
        result = _create(project, "Secret title", "Secret description", token=token)
        _create(project, "Secret title", "Secret description", token=token)
    line = f"story_created user={project.owner_user_id} project={project.id} story={result.story_id}"
    assert caplog.text.count("story_created") == 1 and line in caplog.text
    assert "Secret" not in caplog.text


# --- list_project_stories ----------------------------------------------------------------------

def test_stories_are_newest_first_and_only_from_the_project(project, make_project, make_story):
    now = datetime(2026, 12, 28, tzinfo=timezone.utc)
    middle = make_story(project, "Middle", created_at=now)
    tied = make_story(project, "Tied with middle", created_at=now)
    oldest = make_story(project, "Oldest", created_at=now - timedelta(days=1))
    newest = make_story(project, "Newest", created_at=now + timedelta(days=1))
    make_story(make_project(project.owner, "Other project"), "Not here")
    assert list_project_stories(project.id) == [newest, tied, middle, oldest]


def test_no_stories(project):
    assert list_project_stories(project.id) == []


def test_list_does_not_load_descriptions(project, make_story):
    make_story(project, description="Long text")
    project_id = project.id
    db.session.expunge_all()
    assert "description" in inspect(list_project_stories(project_id)[0]).unloaded


# --- get_project_story -------------------------------------------------------------------------

def test_story_is_found_only_through_its_project_by_someone_who_can_see_it(
    project, make_user, make_project, make_story
):
    owner_id, story = project.owner_user_id, make_story(project)
    assert get_project_story(owner_id, project.id, story.id) == story
    assert get_project_story(owner_id, project.id, story.id + 1) is None
    assert get_project_story(owner_id, make_project(project.owner, "Other").id, story.id) is None
    assert get_project_story(make_user(email="other@example.edu").id, project.id, story.id) is None
