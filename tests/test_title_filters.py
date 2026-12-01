"""Album and track title filters, including MA's split-off `version` field.

The fixtures are real Music Assistant payloads (trimmed): Johnny Mathis'
"Christmas (Instrumentals + Karaoke)" arrives as name "Christmas" with
version "Instrumentals + Karaoke", and its tracks as e.g. "Sleigh Ride" with
version "Karaoke/TV". Two of those tracks played on the holidays playlist.
"""
from custom_components.ai_jukebox.build.catalog import (
    _filter_albums,
    filter_for_playlist,
    is_always_bad,
)
from custom_components.ai_jukebox.build.curate import dedupe_album_tracks


def _album(name, version="", item_id="1", album_type="album"):
    return {"name": name, "version": version, "item_id": item_id,
            "provider": "apple_music", "album_type": album_type, "year": 2000}


def _track(name, version="", n=1):
    return {"name": name, "version": version, "disc_number": 1, "track_number": n}


def test_karaoke_album_dropped_by_version():
    raw = [_album("Christmas", "Instrumentals + Karaoke", "1715373014", "compilation"),
           _album("Merry Christmas", "", "192688332")]
    kept = [a["item_id"] for a in _filter_albums(raw, "Johnny Mathis", "462599")]
    assert kept == ["192688332"]


def test_karaoke_track_dropped_by_version():
    tracks = [_track("Sleigh Ride", "Karaoke/TV", 1),
              _track("It's Beginning to Look Like Christmas", "Karaoke/TV", 2),
              _track("Silver Bells", "", 3)]
    assert [t["name"] for t in dedupe_album_tracks(tracks, exclude_holiday=False)] == ["Silver Bells"]


def test_sound_alike_markers():
    for name in ("Hello (Originally Performed By Adele)",
                 "Hello (In the Style of Adele)",
                 "Hello (Backing Track)"):
        assert is_always_bad(name), name


def test_real_titles_not_flagged():
    for name in ("The Christmas Sing-Along", "Bad Cover Version", "Sleigh Ride",
                 "Songs Made Famous By Johnny Cash",
                 "Starship Trooper"):
        assert not is_always_bad(name), name


def test_live_album_in_version_follows_exclude_live():
    raw = [_album("In Person", "Live", "2"), _album("Open Fire, Two Guitars", "", "3")]
    albums = _filter_albums(raw, "Johnny Mathis", "462599")
    assert {a["item_id"] for a in albums} == {"2", "3"}  # cache keeps both
    assert [a["item_id"] for a in filter_for_playlist(albums, exclude_live=True)] == ["3"]
    assert {a["item_id"] for a in filter_for_playlist(albums, exclude_live=False)} == {"2", "3"}


def test_old_cache_entry_without_version_still_served():
    cached = [{"title": "Christmas", "item_id": "1715373014"},
              {"title": "Tribute to Nat King Cole", "item_id": "9"}]
    assert [a["item_id"] for a in filter_for_playlist(cached, exclude_holiday=False)] == ["1715373014"]
