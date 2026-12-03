"""A grouped session resyncs its speakers as a song starts, at most every
GROUP_RESYNC_INTERVAL, by seeking the leader to 0.
"""

from unittest.mock import AsyncMock

from homeassistant.components.media_player import MediaPlayerEntityFeature, MediaPlayerState
from homeassistant.core import ServiceCall

from custom_components.ai_jukebox import media_player as mp

LEADER = "media_player.main_floor"
MEMBER = "media_player.laundry_room"
FEATURES = int(MediaPlayerEntityFeature.GROUPING | MediaPlayerEntityFeature.SEEK)


def _player(hass, speakers=(LEADER, MEMBER)):
    player = object.__new__(mp.AiJukeboxPlayer)
    player.hass = hass
    player._speakers = list(speakers)
    player._state = MediaPlayerState.PLAYING
    player._regrouping = False
    player._last_resync = None
    player._resync_task = None
    player._playlist_name = "holidays"
    player._reconcile_stopped_survivors = AsyncMock()
    for s in speakers:
        hass.states.async_set(s, "playing", {"supported_features": FEATURES})
    return player


def _capture_seeks(hass):
    calls: list[ServiceCall] = []

    async def seek(call: ServiceCall) -> None:
        calls.append(call)

    hass.services.async_register("media_player", "media_seek", seek)
    return calls


async def test_first_song_change_only_starts_the_clock(hass):
    calls = _capture_seeks(hass)
    player = _player(hass)
    player._maybe_resync_group()
    await hass.async_block_till_done()
    assert calls == []
    assert player._last_resync is not None


async def test_resyncs_after_interval(hass, monkeypatch):
    monkeypatch.setattr(mp, "GROUP_RESYNC_SETTLE", 0)
    calls = _capture_seeks(hass)
    player = _player(hass)
    player._last_resync = hass.loop.time() - mp.GROUP_RESYNC_INTERVAL - 1
    player._maybe_resync_group()
    assert player._regrouping  # guarded before the seek goes out
    await player._resync_task
    assert len(calls) == 1
    assert calls[0].data["seek_position"] == 0
    assert calls[0].data["entity_id"] in (LEADER, [LEADER])
    assert not player._regrouping
    player._reconcile_stopped_survivors.assert_awaited_once()


async def test_no_resync_inside_interval(hass):
    calls = _capture_seeks(hass)
    player = _player(hass)
    player._last_resync = hass.loop.time() - 60
    player._maybe_resync_group()
    await hass.async_block_till_done()
    assert calls == []


async def test_single_speaker_never_resyncs(hass):
    calls = _capture_seeks(hass)
    player = _player(hass, speakers=(LEADER,))
    player._last_resync = hass.loop.time() - mp.GROUP_RESYNC_INTERVAL - 1
    player._maybe_resync_group()
    await hass.async_block_till_done()
    assert calls == []
