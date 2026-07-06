# AI Usage

I used AI assistance while navigating the codebase and debugging. First, I asked AI to help summarize the main Flask structure so I could separate route responsibilities from service responsibilities before changing code. That helped me understand that endpoints in `routes/` mostly parse requests and delegate business logic to functions in `services/`.

Second, I used AI to trace specific flows after I had already found the relevant files. For example, I asked it to walk through how `POST /songs/<song_id>/listen` reaches `record_listening_event()` and then `update_listening_streak()`, and how `GET /feed/<user_id>/listening-now` reaches `get_friends_listening_now()`.

Third, I used AI to explain small pieces of Python behavior that were relevant to the bugs, including what `songs[:-1]` does to a list and what value `datetime.weekday()` returns for Sunday. I verified those explanations by reading the actual source code, checking the seed data comments that documented the 30-minute listening window, and running the project tests. The AI explanations helped me understand the code faster, but I only treated a diagnosis as correct after confirming it against the repo behavior.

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

# Root Cause Analysis

## Issue #1: My listening streak keeps resetting

### How I reproduced it

I reproduced this with the streak test case for a Saturday-to-Sunday listening streak:

```bash
pytest tests/test_streaks.py::test_streak_increments_on_sunday
```

The expected behavior is that listening on Saturday and then again on Sunday should increment the streak from 1 to 2 because those are consecutive calendar days. Before the fix, the test failed because the streak reset to 1 on Sunday.

### How I found the root cause

I traced the listening flow from `routes/songs.py` to `services/streak_service.py`. `POST /songs/<song_id>/listen` calls `record_listening_event()`, which creates a `ListeningEvent` and then calls `update_listening_streak()`. The suspicious logic was in `update_listening_streak()`, where it calculates `days_since_last` and decides whether to increment or reset the streak. I was confident this was the root cause when I saw that the failing test used a Sunday date and the code had a condition that treated Sunday differently from every other consecutive day.

### The root cause

The consecutive-day branch had an extra Sunday check:

```python
elif days_since_last == 1 and today.weekday() != 6:
```

In Python, `today.weekday()` returns `6` for Sunday. That meant a user who listened yesterday and then listened again on Sunday did not enter the increment branch, even though the listens were on consecutive days. The code then fell into the `else` branch and reset the streak to 1.

### My fix and side-effect check

I changed the condition to only check whether the user listened exactly one day ago:

```python
elif days_since_last == 1:
```

This matches the documented streak rule: consecutive calendar days increment the streak, regardless of which weekday today is. I checked the streak tests to make sure same-day listens still do not double count, skipped days still reset, normal consecutive days still increment, and the Saturday-to-Sunday case now increments instead of resetting.

## Issue #2: Friends Listening Now shows people from yesterday

### How I reproduced it

I seeded the database and used the API manually:

```bash
python seed_data.py
flask --app app:create_app run
```

Then I looked up the seeded user IDs and opened the listening-now endpoint for Darius:

```text
GET /feed/<darius_id>/listening-now
```

The response could include friends whose `listened_at` timestamp was many hours old. That is too old for a feature named "Listening Now."

### How I found the root cause

I traced the endpoint from `routes/feed.py` to `services/feed_service.py`. The route `GET /feed/<user_id>/listening-now` calls `get_friends_listening_now()`. That function filters `ListeningEvent` rows using the module-level `RECENT_THRESHOLD`. I also checked `seed_data.py`, which says recent events within the past 30 minutes should appear in "listening now" and older events should not. I was confident this was the root cause because the database query used `RECENT_THRESHOLD` directly as its cutoff, so changing that one value controls exactly which listening events are included.

### The root cause

`services/feed_service.py` defined the recency window as 24 hours:

```python
RECENT_THRESHOLD = timedelta(hours=24)
```

Because the cutoff was one full day, the "Listening Now" feed treated old activity as current activity. That allowed people who listened hours ago or yesterday to appear in the live listening feed.

### My fix and side-effect check

I changed the threshold to 30 minutes:

```python
RECENT_THRESHOLD = timedelta(minutes=30)
```

This matches the seed data comments and keeps "Listening Now" focused on recent listening events. I added `tests/test_feed.py::test_listening_now_excludes_events_older_than_30_minutes` as a regression test. That test creates one friend event from 10 minutes ago and one from 31 minutes ago, then confirms only the 10-minute event appears. I also checked that this change only affects `get_friends_listening_now()` and does not change `get_activity_feed()`, which is intentionally allowed to show older friend activity.

## Issue #3: The same song keeps showing up twice in search

### How I reproduced it

I reproduced this with the search tests:

```bash
pytest tests/test_search.py
```

The tests create songs with zero, one, and multiple tags, then search by title or artist. A song with multiple joined tag rows should still appear once in the returned search results.

### How I found the root cause

I traced `GET /songs/search` from `routes/songs.py` into `services/search_service.py`. The search query joins the song table to the song tag association table. That join can create multiple database rows for the same song when a song has multiple tags. The returned API response should represent songs, not raw joined rows, so duplicate song rows need to be collapsed.

### The root cause

The query joined through `song_tags` but did not explicitly deduplicate the song records:

```python
db.session.query(Song).outerjoin(song_tags, Song.id == song_tags.c.song_id)
```

That made the search behavior depend too much on ORM identity handling instead of expressing the actual result shape the service needs.

### My fix and side-effect check

I added `.distinct()` before `.all()` in the search query:

```python
.distinct()
.all()
```

This makes the duplicate prevention explicit while preserving the existing title and artist matching behavior. I checked the search tests to confirm songs with no tags, one tag, and multiple tags each appear exactly once, and unmatched queries still return an empty list.

## Issue #4: I got notified when a friend added my song to a playlist but not when they rated it

### How I reproduced it

I added notification tests for rating behavior:

```bash
pytest tests/test_notifications.py
```

The main reproduction creates a song shared by one user, has a different user rate it, and then checks whether the original sharer receives a notification.

### How I found the root cause

I traced `POST /songs/<song_id>/rate` from `routes/songs.py` to `services/notification_service.py`. The route calls `rate_song()`, and that service already loads both the `Song` and the rating user. It saves the rating, but unlike `add_to_playlist()`, it did not call `create_notification()` afterward.

### The root cause

`rate_song()` committed the rating and returned it without notifying the song's original sharer:

```python
db.session.commit()
return rating
```

That meant playlist additions generated notifications, but ratings on a shared song did not.

### My fix and side-effect check

I added notification creation for new ratings when the rater is not the original sharer:

```python
if is_new_rating and song.shared_by != user_id:
    create_notification(...)
```

I also tracked whether the rating is new so editing an existing rating does not create repeated notifications. The tests cover friend ratings, self-ratings, and updates to existing ratings.

## Issue #5: The last song in a playlist never shows up

### How I reproduced it

I reproduced this with the playlist tests:

```bash
pytest tests/test_playlists.py
```

The failing tests showed that a playlist created with 5 tracks only returned 4 tracks, and the returned titles stopped at `Track 4` instead of including `Track 5`.

### How I found the root cause

I traced the playlist endpoint from `routes/playlists.py` to `services/playlist_service.py`. `GET /playlists/<playlist_id>/songs` calls `get_playlist_songs()`. The database query returned songs ordered by playlist position, so the query itself looked correct. The problem was in the return statement after the query. I was confident this was the root cause because the failing test showed the final track was missing, and the code used the slice `songs[:-1]`, which removes exactly the final item from the query result.

### The root cause

The service returned this:

```python
return [song.to_dict() for song in songs[:-1]]
```

In Python, `songs[:-1]` returns every item except the final item. That meant the service always dropped the last song from every non-empty playlist.

### My fix and side-effect check

I changed the return statement to include the full list:

```python
return [song.to_dict() for song in songs]
```

This preserves the query order while no longer removing the final song. I checked the playlist tests to confirm the full count is returned, the songs remain in position order, and an empty playlist still returns an empty list. The empty-playlist check matters because removing the slice should not introduce errors when there are no songs to serialize.

# Commit History

These commits are on the `bugfix/mixtape` branch:

```text
c2b8540 fix: notify sharers when songs are rated
d3121d0 fix: deduplicate song search results
5e7fdf9 fix: return final song in playlist results
36d40b8 fix: limit listening now to recent activity
0beed37 fix: allow Sunday listening streak increments
```

Each fixed bug has its own separate `fix:` commit with a message identifying the behavior that changed.
