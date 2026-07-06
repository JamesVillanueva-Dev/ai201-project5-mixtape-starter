"""Tests for friend feed behavior."""

from datetime import datetime, timedelta, timezone

import pytest

from app import create_app, db
from models import ListeningEvent, Song, User, friendships
from services.feed_service import get_friends_listening_now


@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


def test_listening_now_excludes_events_older_than_30_minutes(app):
    """Only very recent friend listens should appear in Listening Now."""
    with app.app_context():
        current_user = User(username="current", email="current@example.com")
        recent_friend = User(username="recent", email="recent@example.com")
        old_friend = User(username="old", email="old@example.com")
        db.session.add_all([current_user, recent_friend, old_friend])
        db.session.flush()

        for friend in (recent_friend, old_friend):
            db.session.execute(
                friendships.insert().values(
                    user_id=current_user.id,
                    friend_id=friend.id,
                )
            )

        recent_song = Song(title="Fresh Track", artist="Now", shared_by=recent_friend.id)
        old_song = Song(title="Old Track", artist="Earlier", shared_by=old_friend.id)
        db.session.add_all([recent_song, old_song])
        db.session.flush()

        now = datetime.now(timezone.utc)
        db.session.add_all(
            [
                ListeningEvent(
                    user_id=recent_friend.id,
                    song_id=recent_song.id,
                    listened_at=now - timedelta(minutes=10),
                ),
                ListeningEvent(
                    user_id=old_friend.id,
                    song_id=old_song.id,
                    listened_at=now - timedelta(minutes=31),
                ),
            ]
        )
        db.session.commit()

        results = get_friends_listening_now(current_user.id)
        usernames = [item["friend"]["username"] for item in results]

        assert usernames == ["recent"]
