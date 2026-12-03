"""A paused group is a session pause, not every speaker leaving.

Replays 2026-11-30 02:53:29 UTC: pausing a two-speaker holidays session put
the leader in PAUSED, the listener detached it, and the session ended.
"""

from unittest.mock import AsyncMock

from homeassistant.components.media_player import MediaPlayerEntityFeature, MediaPlayerState

from custom_components.ai_jukebox import media_player as mp
from custom_components.ai_jukebox.const import ACTIVITY_PAUSED, ACTIVITY_PLAYING

LEADER = "media_player.main_floor"
MEMBER = "media_player.laundry_room"
GROUPING = int(MediaPlayerEntityFeature.GROUPING)


def _player(hass, state=MediaPlayerState.PLAYING):
    player = object.__new__(mp.AiJukeboxPlayer)
    player.hass = hass
    player._speakers = [LEADER, MEMBER]
    player._grouped_seen = {MEMBER}
    player._state = state
    player._activity = ACTIVITY_PLAYING if state == MediaPlayerState.PLAYING else ACTIVITY_PAUSED
    player._regrouping = False
    player._ma_recovering = False
    player._ma_outage_at = None
    player._playlist_name = "holidays"
    player.async_detach_speakers = AsyncMock()
    player.async_attach_speakers = AsyncMock()
    player._reconcile_now_playing = AsyncMock(return_value=False)
    player._touch = lambda: None
    player._safe_write_state = lambda: None
    hass.data.setdefault(mp.DOMAIN, {})
    return player


def _set(hass, entity_id, state, members=(LEADER, MEMBER)):
    hass.states.async_set(
        entity_id, state,
        {"supported_features": GROUPING, "group_members": list(members)},
    )
    return hass.states.get(entity_id)


async def test_leader_paused_pauses_session_instead_of_detaching(hass):
    player = _player(hass)
    _set(hass, MEMBER, "playing")
    new = _set(hass, LEADER, "paused")

    await player._async_handle_speaker_update(new)

    player.async_detach_speakers.assert_not_called()
    assert player._state == MediaPlayerState.PAUSED


async def test_member_paused_after_its_group_paused_is_not_detached(hass):
    player = _player(hass)
    _set(hass, LEADER, "paused")
    new = _set(hass, MEMBER, "paused")

    await player._async_handle_speaker_update(new)

    player.async_detach_speakers.assert_not_called()


async def test_pause_from_the_jukebox_itself_detaches_nothing(hass):
    player = _player(hass, MediaPlayerState.PAUSED)
    _set(hass, LEADER, "playing")
    new = _set(hass, MEMBER, "paused")

    await player._async_handle_speaker_update(new)

    player.async_detach_speakers.assert_not_called()


async def test_member_paused_while_group_plays_still_leaves(hass):
    player = _player(hass)
    _set(hass, LEADER, "playing")
    new = _set(hass, MEMBER, "paused")

    await player._async_handle_speaker_update(new)

    player.async_detach_speakers.assert_awaited_once_with([MEMBER])


async def test_primary_resuming_unpauses_session(hass):
    player = _player(hass, MediaPlayerState.PAUSED)
    _set(hass, MEMBER, "playing")
    new = _set(hass, LEADER, "playing")

    await player._async_handle_speaker_update(new)

    assert player._state == MediaPlayerState.PLAYING
