import pytest

from app.services.email_address import is_valid_email, normalize_email


@pytest.mark.parametrize("raw,expected", [("  Sam@Example.EDU\n", "sam@example.edu"), ("", ""), (None, "")])
def test_normalize(raw, expected):
    assert normalize_email(raw) == expected


@pytest.mark.parametrize(
    "email", ["sam@example.edu", "first.last+tag@mail.example.co.uk", "o'neil_1@example.edu", "x" * 308 + "@example.edu"]
)
def test_ordinary_addresses_are_valid(email):
    assert is_valid_email(email)


@pytest.mark.parametrize(
    "email",
    [
        "", "sam", "sam@", "@example.edu", "sam@example", "sam@.edu", "sam@example.", "a@b@example.edu",
        "a,b@x.com", "a;b@x.com", "a:b@x.com", "<a@x.com>", "a@x.com>", '"a"@x.com', "a(b)@x.com", "a[b]@x.com",
        "a\\b@x.com", "a b@x.com", "a@x.com\nbcc:z@y.com", "a\x00@x.com", "a\x7f@x.com", "é@x.com", "a@éx.com",
        "a..b@x.com", ".a@x.com", "a@x..com",
        "x" * 309 + "@example.edu",
    ],
)
def test_unsafe_or_malformed_addresses_are_rejected(email):
    assert not is_valid_email(email)
