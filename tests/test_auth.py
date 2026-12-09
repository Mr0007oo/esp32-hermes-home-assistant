from dataclasses import replace

from app.auth import issue_admin_session, verify_admin_session
from app.config import Settings


def test_admin_session_is_signed_and_expires():
    settings = replace(
        Settings.from_env(),
        admin_username="admin-test",
        admin_password="password-test",
        admin_session_secret="unit-test-session-secret-with-more-than-32-bytes",
    )
    token = issue_admin_session(settings, now=1000)
    assert verify_admin_session(token, settings, now=1001)
    assert not verify_admin_session(token, settings, now=1000 + 8 * 60 * 60)
    assert not verify_admin_session(token + "tampered", settings, now=1001)
