"""Tests for notification behavior."""

import pytest

from app import create_app, db
from models import Notification, Song, User
from services.notification_service import rate_song


@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture
def shared_song(app):
    with app.app_context():
        sharer = User(username="sharer", email="sharer@example.com")
        friend = User(username="friend", email="friend@example.com")
        db.session.add_all([sharer, friend])
        db.session.flush()

        song = Song(title="Shared Track", artist="The Friends", shared_by=sharer.id)
        db.session.add(song)
        db.session.commit()

        yield {"sharer": sharer, "friend": friend, "song": song}


def test_rate_song_notifies_original_sharer(app, shared_song):
    """A friend rating a shared song should notify the original sharer."""
    with app.app_context():
        sharer = db.session.get(User, shared_song["sharer"].id)
        friend = db.session.get(User, shared_song["friend"].id)
        song = db.session.get(Song, shared_song["song"].id)

        rate_song(friend.id, song.id, 5)

        notification = db.session.query(Notification).filter_by(user_id=sharer.id).one()
        assert notification.notification_type == "song_rated"
        assert "friend rated your song 'Shared Track' 5/5." == notification.body


def test_rate_song_does_not_notify_self_rating(app, shared_song):
    """Users should not be notified when they rate their own songs."""
    with app.app_context():
        sharer = db.session.get(User, shared_song["sharer"].id)
        song = db.session.get(Song, shared_song["song"].id)

        rate_song(sharer.id, song.id, 4)

        notifications = db.session.query(Notification).filter_by(user_id=sharer.id).all()
        assert notifications == []


def test_updating_existing_rating_does_not_duplicate_notification(app, shared_song):
    """Editing an existing rating should not create repeated notifications."""
    with app.app_context():
        sharer = db.session.get(User, shared_song["sharer"].id)
        friend = db.session.get(User, shared_song["friend"].id)
        song = db.session.get(Song, shared_song["song"].id)

        rate_song(friend.id, song.id, 4)
        rate_song(friend.id, song.id, 5)

        notifications = db.session.query(Notification).filter_by(user_id=sharer.id).all()
        assert len(notifications) == 1
