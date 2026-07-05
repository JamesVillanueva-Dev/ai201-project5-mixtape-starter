# Mixtape Codebase Map

## Main Files

### `app.py`

This is the Flask application entry point. It creates the Flask app, configures the database connection, initializes SQLAlchemy, registers the route blueprints, and creates database tables inside the app context.

Main responsibilities:

- Defines the shared `db = SQLAlchemy()` object.
- Defines `create_app(config=None)`, the app factory used by tests and local running.
- Registers the `/songs`, `/playlists`, `/users`, and `/feed` route groups.
- Runs the app in debug mode when executed directly.

### `models.py`

This file defines the database structure for the app using SQLAlchemy models.

Main responsibilities:

- Defines helper function `generate_uuid()` for model primary keys.
- Defines association tables for friendships, song tags, and playlist song entries.
- Defines the core models: `User`, `Tag`, `Song`, `ListeningEvent`, `Rating`, `Playlist`, and `Notification`.
- Provides `to_dict()` methods on most models so routes can return JSON responses.

Important relationships:

- Users can have many friends through the `friendships` table.
- Songs can have many tags through the `song_tags` table.
- Playlists can contain many songs through the `playlist_entries` table.
- Listening events, ratings, playlists, and notifications all connect back to users.

### `routes/songs.py`

This file defines HTTP endpoints related to songs.

Main responsibilities:

- `GET /songs/search`: searches for songs by title or artist.
- `GET /songs/<song_id>`: returns details for one song.
- `POST /songs/<song_id>/rate`: lets a user rate a song.
- `POST /songs/<song_id>/listen`: records that a user listened to a song.

This route file does not contain much business logic itself. It mostly validates request data, calls service functions, and converts the result to JSON.

### `routes/playlists.py`

This file defines HTTP endpoints related to playlists.

Main responsibilities:

- `POST /playlists/`: creates a playlist.
- `GET /playlists/<playlist_id>`: returns playlist metadata.
- `GET /playlists/<playlist_id>/songs`: returns songs in a playlist.
- `POST /playlists/<playlist_id>/songs`: adds a song to a playlist.

The actual playlist and notification logic is delegated to service functions.

### `routes/users.py`

This file defines HTTP endpoints related to users.

Main responsibilities:

- `GET /users/<user_id>`: returns a user profile.
- `GET /users/<user_id>/streak`: returns a user's listening streak.
- `GET /users/<user_id>/notifications`: returns notifications for a user.
- `POST /users/notifications/<notification_id>/read`: marks a notification as read.

### `routes/feed.py`

This file defines HTTP endpoints for friend activity feeds.

Main responsibilities:

- `GET /feed/<user_id>/listening-now`: returns friends who listened recently.
- `GET /feed/<user_id>/activity`: returns recent friend listening activity.

### `services/streak_service.py`

This service handles listening streak behavior.

Main functions:

- `record_listening_event(user_id, song_id)`: creates a listening event and updates the user's streak.
- `update_listening_streak(user, now)`: applies the streak rules based on the user's last listening date.
- `get_streak(user_id)`: returns the user's current streak.

### `services/feed_service.py`

This service handles feed logic.

Main functions:

- `get_friends_listening_now(user_id)`: finds recent listening events from the user's friends and returns the most recent song per friend.
- `get_activity_feed(user_id, limit=20)`: returns the most recent listening events from the user's friends.

### `services/search_service.py`

This service handles song search and song lookup.

Main functions:

- `search_songs(query)`: searches songs by title or artist using case-insensitive matching.
- `get_song(song_id)`: returns one song by ID or raises an error if it does not exist.

### `services/playlist_service.py`

This service handles playlist creation and playlist retrieval.

Main functions:

- `create_playlist(name, created_by_user_id, is_collaborative=True)`: creates a playlist for an existing user.
- `get_playlist_songs(playlist_id)`: returns songs from a playlist in playlist order.
- `get_playlist(playlist_id)`: returns playlist metadata.
- `get_user_playlists(user_id)`: returns all playlists created by one user.

### `services/notification_service.py`

This service handles notification behavior and some user interactions that can create notifications.

Main functions:

- `create_notification(user_id, notification_type, body)`: creates a notification.
- `add_to_playlist(playlist_id, song_id, added_by_user_id)`: adds a song to a playlist and notifies the song's original sharer if another user added it.
- `rate_song(user_id, song_id, score)`: creates or updates a user's rating for a song.
- `get_notifications(user_id, unread_only=False)`: returns notifications for a user.
- `mark_as_read(notification_id)`: marks a notification as read.

### `seed_data.py`

This script populates the database with sample users, friendships, songs, tags, playlists, ratings, listening events, and notifications.

### `tests/`

The tests focus on expected behavior for the services layer.

Main test files:

- `tests/test_streaks.py`: tests listening streak behavior.
- `tests/test_search.py`: tests song search behavior.
- `tests/test_playlists.py`: tests playlist behavior.

## Feature Data Flow: Adding a Song to a Playlist Triggers a Notification

One important feature is adding a song to a playlist and notifying the person who originally shared that song.

Flow:

1. A client sends `POST /playlists/<playlist_id>/songs`.
2. `routes/playlists.py` handles the request in `add_song(playlist_id)`.
3. The route reads `song_id` and `added_by` from the JSON request body.
4. If either value is missing, the route returns a `400` error.
5. The route calls `notification_service.add_to_playlist(playlist_id, song_id, added_by)`.
6. `add_to_playlist()` loads the `Song`, `User`, and `Playlist` records from the database.
7. If any of those records do not exist, it raises a `ValueError`.
8. If the song is not already in the playlist, the service appends it to `playlist.songs` and commits the database change.
9. The service checks whether the person adding the song is different from the person who originally shared the song.
10. If they are different, the service calls `create_notification()`.
11. `create_notification()` creates a `Notification` record for the original sharer and commits it.
12. The route returns `{"message": "Song added to playlist"}` with a `201` status.

The route layer owns HTTP details like request parsing and response codes. The service layer owns the actual app behavior: validating database records, modifying relationships, committing changes, and creating notifications.

## Feature Data Flow: Listening to a Song Updates the Feed

Another important flow is how a song appears in a friend's feed after a user listens to it.

Flow:

1. A client sends `POST /songs/<song_id>/listen`.
2. `routes/songs.py` handles the request in `listen(song_id)`.
3. The route reads `user_id` from the JSON request body.
4. The route calls `streak_service.record_listening_event(user_id, song_id)`.
5. `record_listening_event()` loads the user, creates a `ListeningEvent`, updates the user's streak, commits the database change, and returns the event.
6. Later, another user sends `GET /feed/<user_id>/listening-now`.
7. `routes/feed.py` handles the request in `listening_now(user_id)`.
8. The route calls `feed_service.get_friends_listening_now(user_id)`.
9. `get_friends_listening_now()` loads the current user and gets their friend IDs.
10. It queries recent `ListeningEvent` rows from those friends.
11. It loads the matching friend and song records for each event.
12. It returns a list of feed items containing friend data, song data, and the listening timestamp.

## Organization Patterns

The app follows a simple Flask structure with clear separation between routes, services, and models.

Patterns I noticed:

- `app.py` creates the app and registers blueprints.
- `models.py` defines persistent data and relationships.
- `routes/` files define HTTP endpoints and keep request/response handling close to Flask.
- `services/` files contain the main business logic.
- Routes usually catch `ValueError` from services and turn those errors into JSON responses.
- Most model objects provide a `to_dict()` method so service results can be serialized easily.
- The services use `db.session.get()` for primary-key lookups.
- Most write operations commit directly inside the service function.
- Many features start at a route, call one service function, and then rely on SQLAlchemy relationships to connect related records.
- The known bugs in the project are concentrated in the service layer, which matches the README's guidance.

