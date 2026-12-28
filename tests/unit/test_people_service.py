import logging
from datetime import datetime, timedelta, timezone

import pytest
import requests
from freezegun import freeze_time
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import ADMINISTRATOR, InvitationEmail, ProjectInvitation, ProjectMember, Story
from app.services import people_service
from app.services.people_service import (
    EmailStatus,
    PeopleStatus,
    accept_invitations,
    cancel,
    invite,
    list_developers,
    list_pending,
    remove,
    resend,
)
from app.services.project_service import get_visible_project

NOW = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def owner(make_user):
    return make_user(email="lead@example.edu", display_name="Lee Lead")


@pytest.fixture
def project(owner, make_project):
    return make_project(owner, "Sprint Board")


@pytest.fixture
def sam(make_user):
    return make_user(email="sam@example.edu", display_name="Sam Developer")


def _invite(project, email):
    return invite(project.owner_user_id, project.id, email)


def _outcome(result):
    return result.status, result.email_status


def _members(project):
    return [d.user_id for d in list_developers(project.id)]


def _pending(project):
    return [i.email for i in list_pending(project.id)]


def _boom(error):
    def raise_error(*args, **kwargs):
        raise error
    return raise_error


# --- invite: who ends up where -----------------------------------------------------------------

@pytest.mark.parametrize("typed", ["sam@example.edu", "  SAM@Example.EDU "])
def test_person_with_an_account_is_added_at_once(fake_gmail, project, sam, make_invitation, typed):
    make_invitation(project, "sam@example.edu")  # left over from before they had an account
    assert _outcome(_invite(project, typed)) == (PeopleStatus.ADDED, EmailStatus.SENT)
    assert _members(project) == [sam.id] and _pending(project) == []
    assert db.session.query(ProjectMember).one().added_by_user_id == project.owner_user_id


def test_person_without_an_account_is_left_pending(fake_gmail, project):
    assert _outcome(_invite(project, " New@Example.EDU ")) == (PeopleStatus.INVITED, EmailStatus.SENT)
    invitation = db.session.query(ProjectInvitation).one()
    assert (invitation.email, invitation.invited_by_user_id) == ("new@example.edu", project.owner_user_id)
    assert _members(project) == []


@pytest.mark.parametrize(
    "email,error",
    [
        ("", "invite_email_invalid"), (None, "invite_email_invalid"), ("x", "invite_email_invalid"),
        ("a,b@example.edu", "invite_email_invalid"), ("LEAD@example.edu", "invite_self"),
        ("sam@example.edu", "invite_already_member"),
    ],
)
def test_rejected_addresses_change_and_send_nothing(fake_gmail, project, sam, make_member, email, error):
    make_member(project, sam)
    result = _invite(project, email)
    assert (result.status, result.error, result.email_status) == (PeopleStatus.INVALID, error, None)
    assert _members(project) == [sam.id] and _pending(project) == [] and fake_gmail.requests == []


def test_only_the_owner_can_invite_or_resend(fake_gmail, project, sam, make_user, make_member, make_invitation):
    make_member(project, sam)
    stranger = make_user(email="admin@example.edu", roles=(ADMINISTRATOR,))
    invitation = make_invitation(project, "new@example.edu")
    for user, status in ((sam, PeopleStatus.FORBIDDEN), (stranger, PeopleStatus.NOT_FOUND)):
        assert invite(user.id, project.id, "x@example.edu").status is status
        assert invite(user.id, project.id, "").status is status
        assert resend(user.id, project.id, invitation.id).status is status
    assert invite(project.owner_user_id, project.id + 1, "x@example.edu").status is PeopleStatus.NOT_FOUND
    assert _pending(project) == ["new@example.edu"] and fake_gmail.requests == []


# --- invite: the email -------------------------------------------------------------------------

def test_email_to_a_person_with_an_account(fake_gmail, project, sam):
    _invite(project, sam.email)
    message = fake_gmail.messages[0]
    assert message["To"] == "sam@example.edu"
    assert message["Subject"] == "You've been added to Sprint Board on Sprint Board"
    assert fake_gmail.text() == (
        'Lee Lead added you to the project "Sprint Board" on Sprint Board.\n\n'
        f"Open the project:\nhttps://board.example.com/projects/{project.id}\n"
    )


def test_email_to_a_person_without_an_account(fake_gmail, project):
    _invite(project, "new@example.edu")
    message = fake_gmail.messages[0]
    assert message["Subject"] == "Lee Lead invited you to Sprint Board on Sprint Board"
    assert fake_gmail.text() == (
        'Lee Lead invited you to the project "Sprint Board" on Sprint Board.\n\n'
        "To join, open this link and sign in with a Google account that uses this address: new@example.edu\n"
        f"https://board.example.com/projects/{project.id}\n\n"
        "Signing in creates your account. If you weren't expecting this, you can ignore it.\n"
    )


def test_names_cannot_change_the_message(fake_gmail, make_user, make_project):
    owner = make_user(email="o@example.edu", display_name="Lee\r\nBcc: x@example.com")
    project = make_project(owner, "<b>Board</b>\n\x00Next")
    assert _invite(project, "new@example.edu").email_status is EmailStatus.SENT
    message = fake_gmail.messages[0]
    assert message["Subject"] == "Lee Bcc: x@example.com invited you to <b>Board</b> Next on Sprint Board"
    assert message["Bcc"] is None


# --- limits ------------------------------------------------------------------------------------

def test_one_email_a_minute_for_the_same_project_and_address(fake_gmail, project, owner, make_project):
    other = make_project(owner, "Other")
    with freeze_time(NOW) as clock:
        _invite(project, "new@example.edu")
        assert _invite(other, "new@example.edu").email_status is EmailStatus.SENT
        assert _invite(project, "else@example.edu").email_status is EmailStatus.SENT
        clock.tick(59)
        assert _outcome(_invite(project, "new@example.edu")) == (PeopleStatus.INVITED, EmailStatus.TOO_SOON)
        db.session.query(ProjectInvitation).delete()  # cancelled, then invited again
        db.session.commit()
        assert _outcome(_invite(project, "new@example.edu")) == (PeopleStatus.INVITED, EmailStatus.TOO_SOON)
        clock.tick(1)
        assert _invite(project, "new@example.edu").email_status is EmailStatus.SENT
    assert _pending(project) == ["new@example.edu"] and len(fake_gmail.messages) == 4


def _add_emails(project, count, claimed_at):
    db.session.add_all(
        InvitationEmail(project_id=project.id, sender_user_id=project.owner_user_id,
                        email=f"{count}-{n}@example.edu", claimed_at=claimed_at)
        for n in range(count)
    )
    db.session.commit()


def test_fifty_emails_a_day_across_all_projects(fake_gmail, project, owner, sam, make_user, make_project):
    _add_emails(make_project(owner, "Other"), 49, NOW - timedelta(hours=23))
    _add_emails(make_project(make_user(email="o2@example.edu"), "Not theirs"), 60, NOW)
    with freeze_time(NOW):
        assert _invite(project, "fifty@example.edu").email_status is EmailStatus.SENT
        assert _outcome(_invite(project, "next@example.edu")) == (PeopleStatus.INVITED, EmailStatus.DAILY_LIMIT)
        assert _outcome(_invite(project, sam.email)) == (PeopleStatus.ADDED, EmailStatus.DAILY_LIMIT)
    assert len(fake_gmail.messages) == 1


def test_old_email_records_are_deleted_and_not_counted(fake_gmail, project):
    _add_emails(project, 50, NOW - timedelta(hours=24))
    with freeze_time(NOW):
        assert _invite(project, "new@example.edu").email_status is EmailStatus.SENT
    assert db.session.query(InvitationEmail).one().email == "new@example.edu"


# --- failures ----------------------------------------------------------------------------------

def test_failed_email_keeps_the_person_and_allows_a_retry(fake_gmail, project, sam):
    fake_gmail.send_answer = (500, b"")
    assert _outcome(_invite(project, sam.email)) == (PeopleStatus.ADDED, EmailStatus.NOT_SENT)
    assert _outcome(_invite(project, "new@example.edu")) == (PeopleStatus.INVITED, EmailStatus.NOT_SENT)
    assert _members(project) == [sam.id] and _pending(project) == ["new@example.edu"]
    fake_gmail.send_answer = (200, {"id": "1"})
    assert _invite(project, "new@example.edu").email_status is EmailStatus.SENT


def test_unclear_answer_makes_a_retry_wait(fake_gmail, project):
    fake_gmail.send_answer = requests.ReadTimeout()
    assert _outcome(_invite(project, "new@example.edu")) == (PeopleStatus.INVITED, EmailStatus.NOT_SENT)
    assert _invite(project, "new@example.edu").email_status is EmailStatus.TOO_SOON


def test_everything_is_saved_before_google_is_called(fake_gmail, project):
    seen = []

    def check():
        db.session.rollback()  # anything not committed would disappear
        seen.append((_pending(project), db.session.query(InvitationEmail).count()))

    project_id, fake_gmail.before_send = project.id, check
    assert invite(project.owner_user_id, project_id, "new@example.edu").email_status is EmailStatus.SENT
    assert seen == [(["new@example.edu"], 1)]


def test_database_error_saves_and_sends_nothing(fake_gmail, project, monkeypatch, caplog):
    with monkeypatch.context() as patch, caplog.at_level(logging.INFO, logger="app"):
        patch.setattr(db.session, "commit", _boom(SQLAlchemyError("db down")))
        assert _outcome(_invite(project, "new@example.edu")) == (PeopleStatus.FAILED, None)
    assert _pending(project) == [] and fake_gmail.requests == []
    assert "people_change_failed" in caplog.text and "new@example.edu" not in caplog.text


def test_database_error_after_a_failed_email_is_harmless(fake_gmail, project, monkeypatch):
    fake_gmail.send_answer = (500, b"")
    fake_gmail.before_send = lambda: monkeypatch.setattr(db.session, "commit", _boom(SQLAlchemyError("db down")))
    assert _outcome(_invite(project, "new@example.edu")) == (PeopleStatus.INVITED, EmailStatus.NOT_SENT)


def test_logs_have_ids_but_no_addresses_or_names(fake_gmail, project, sam, caplog):
    with caplog.at_level(logging.DEBUG):
        _invite(project, sam.email)
        _invite(project, "new@example.edu")
    assert f"developer_added owner={project.owner_user_id} project={project.id} user={sam.id}" in caplog.text
    assert f"invitation_saved owner={project.owner_user_id} project={project.id}" in caplog.text
    for private in ("example.edu", "Lee Lead", "Sam Developer"):
        assert private not in caplog.text


# --- resend ------------------------------------------------------------------------------------

def test_resend_emails_again_and_keeps_one_invitation(fake_gmail, project, make_invitation):
    invitation = make_invitation(project, "new@example.edu")
    assert _outcome(resend(project.owner_user_id, project.id, invitation.id)) == (
        PeopleStatus.INVITED, EmailStatus.SENT,
    )
    assert resend(project.owner_user_id, project.id, invitation.id).email_status is EmailStatus.TOO_SOON
    assert _pending(project) == ["new@example.edu"] and len(fake_gmail.messages) == 1


def test_resend_needs_a_pending_invitation_of_that_project(fake_gmail, project, owner, make_project, make_invitation):
    elsewhere = make_invitation(make_project(owner, "Other"), "new@example.edu")
    for invitation_id in (elsewhere.id, 999):
        assert resend(owner.id, project.id, invitation_id).status is PeopleStatus.GONE
    assert fake_gmail.requests == []


def test_resend_adds_a_person_who_now_has_an_account(fake_gmail, project, sam, make_invitation):
    invitation = make_invitation(project, sam.email)
    assert resend(project.owner_user_id, project.id, invitation.id).status is PeopleStatus.ADDED
    assert _members(project) == [sam.id] and _pending(project) == []


@pytest.mark.parametrize("who", ["member", "owner"])
def test_resend_for_someone_already_there_only_tidies_up(
    fake_gmail, project, owner, sam, make_member, make_invitation, who
):
    make_member(project, sam)
    invitation = make_invitation(project, sam.email if who == "member" else owner.email)
    assert resend(owner.id, project.id, invitation.id).status is PeopleStatus.GONE
    assert _members(project) == [sam.id] and _pending(project) == [] and fake_gmail.requests == []


def test_resend_database_error(fake_gmail, project, make_invitation, monkeypatch):
    invitation = make_invitation(project, "new@example.edu")
    monkeypatch.setattr(db.session, "commit", _boom(SQLAlchemyError("db down")))
    assert resend(project.owner_user_id, project.id, invitation.id).status is PeopleStatus.FAILED
    assert fake_gmail.requests == []


# --- lists -------------------------------------------------------------------------------------

def test_lists_are_ordered(project, make_user, make_member, make_invitation):
    for name in ("zed", "Amy", "bob"):
        make_member(project, make_user(email=f"{name.lower()}@example.edu", display_name=name))
    make_invitation(project, "old@example.edu", created_at=NOW)
    make_invitation(project, "new@example.edu", created_at=NOW + timedelta(hours=1))
    assert [d.display_name for d in list_developers(project.id)] == ["Amy", "bob", "zed"]
    assert _pending(project) == ["new@example.edu", "old@example.edu"]


def test_resend_when_the_person_joins_at_that_moment(fake_gmail, project, sam, make_invitation, make_member, monkeypatch):
    invitation = make_invitation(project, sam.email)
    real_invite = people_service.invite

    def join_first(*args):
        make_member(project, sam)
        return real_invite(*args)

    monkeypatch.setattr(people_service, "invite", join_first)
    assert resend(project.owner_user_id, project.id, invitation.id).status is PeopleStatus.GONE
    assert fake_gmail.requests == []


# --- cancel and remove -------------------------------------------------------------------------

def test_cancel_works_once_and_ends_the_invitation(project, make_invitation, make_user, caplog):
    invitation_id = make_invitation(project, "new@example.edu").id
    with caplog.at_level(logging.INFO, logger="app"):
        assert cancel(project.owner_user_id, project.id, invitation_id) is PeopleStatus.CANCELLED
    assert cancel(project.owner_user_id, project.id, invitation_id) is PeopleStatus.GONE
    assert f"project={project.id} invitation={invitation_id}" in caplog.text
    assert "new@example.edu" not in caplog.text
    late = make_user(email="new@example.edu")
    assert accept_invitations(late) == [] and get_visible_project(late.id, project.id) is None


def test_cancel_only_affects_a_pending_invitation_of_that_project(
    project, owner, sam, make_project, make_invitation
):
    elsewhere = make_invitation(make_project(owner, "Other"), "new@example.edu")
    accepted_id = make_invitation(project, sam.email).id
    accept_invitations(sam)
    db.session.commit()
    for invitation_id in (elsewhere.id, accepted_id):
        assert cancel(owner.id, project.id, invitation_id) is PeopleStatus.GONE
    assert _members(project) == [sam.id] and db.session.query(ProjectInvitation).count() == 1


def test_remove_ends_access_and_keeps_stories(project, owner, sam, make_project, make_member, make_story, caplog):
    other = make_project(owner, "Other")
    make_member(project, sam)
    make_member(other, sam)
    make_story(project, "By Sam", creator=sam)
    with caplog.at_level(logging.INFO, logger="app"):
        assert remove(owner.id, project.id, sam.id) is PeopleStatus.REMOVED
    assert remove(owner.id, project.id, sam.id) is PeopleStatus.GONE
    assert f"developer_removed owner={owner.id} project={project.id} user={sam.id}" in caplog.text
    assert get_visible_project(sam.id, project.id) is None and _members(other) == [sam.id]
    assert db.session.query(Story).one().creator == sam


def test_people_can_be_invited_again(fake_gmail, project, owner, sam, make_member, make_invitation):
    make_member(project, sam)
    remove(owner.id, project.id, sam.id)
    cancel(owner.id, project.id, make_invitation(project, "new@example.edu").id)
    assert _invite(project, sam.email).status is PeopleStatus.ADDED
    assert _invite(project, "new@example.edu").status is PeopleStatus.INVITED


def test_owner_cannot_be_removed(project, owner):
    assert remove(owner.id, project.id, owner.id) is PeopleStatus.GONE
    assert get_visible_project(owner.id, project.id) == project


def test_only_the_owner_can_cancel_or_remove(project, sam, make_user, make_member, make_invitation):
    make_member(project, sam)
    invitation, stranger = make_invitation(project, "new@example.edu"), make_user(email="x@example.edu")
    for user, status in ((sam, PeopleStatus.FORBIDDEN), (stranger, PeopleStatus.NOT_FOUND)):
        assert cancel(user.id, project.id, invitation.id) is status
        assert remove(user.id, project.id, sam.id) is status
    assert _members(project) == [sam.id] and _pending(project) == ["new@example.edu"]


def test_cancel_and_remove_database_error(project, sam, make_member, make_invitation, monkeypatch):
    make_member(project, sam)
    owner_id, project_id, invitation_id = project.owner_user_id, project.id, make_invitation(project, "n@example.edu").id
    sam_id = sam.id
    with monkeypatch.context() as patch:
        patch.setattr(db.session, "commit", _boom(SQLAlchemyError("db down")))
        assert cancel(owner_id, project_id, invitation_id) is PeopleStatus.FAILED
        assert remove(owner_id, project_id, sam_id) is PeopleStatus.FAILED
    assert _members(project) == [sam_id] and _pending(project) == ["n@example.edu"]
