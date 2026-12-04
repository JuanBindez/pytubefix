from unittest import mock

import pytest

import pytubefix.exceptions as exc
from pytubefix import YouTube
from pytubefix import playability as pb
from pytubefix.playability import playability_error

VIDEO_ID = '9bZkp7q19f0'
REGION = 'The uploader has not made this video available in your country'
COPYRIGHT = 'Someone blocked it in your country on copyright grounds'
REMOVED = 'This video has been removed by the uploader'


@pytest.mark.parametrize(
    ('status', 'reason', 'expected'),
    [
        ('UNPLAYABLE', pb.MEMBERS_ONLY, exc.MembersOnly),
        ('UNPLAYABLE', 'x ' + pb.MEMBERS_ONLY_SHORT, exc.MembersOnly),
        ('UNPLAYABLE', 'This live stream recording is not available.',
         exc.RecordingUnavailable),
        ('UNPLAYABLE', pb.AGE_CHECK_ACCOUNT,
         exc.AgeCheckRequiredAccountError),
        ('UNPLAYABLE', REGION, exc.VideoRegionBlocked),
        ('UNPLAYABLE', COPYRIGHT, exc.VideoBlockedByCopyright),
        ('UNPLAYABLE', 'Anything else', exc.VideoUnavailable),
        ('LOGIN_REQUIRED', 'Sign in to confirm your age',
         exc.AgeRestrictedError),
        ('LOGIN_REQUIRED', 'Sign in to confirm you’re not a bot',
         exc.BotDetection),
        ('LOGIN_REQUIRED', 'Private video', exc.LoginRequired),
        ('AGE_CHECK_REQUIRED', 'Confirm your age',
         exc.AgeCheckRequiredError),
        ('LIVE_STREAM_OFFLINE', 'Premieres soon', exc.LiveStreamOffline),
        ('ERROR', 'Video unavailable', exc.VideoUnavailable),
        ('ERROR', 'This video is private', exc.VideoPrivate),
        ('ERROR', 'This video is unavailable', exc.VideoUnavailable),
        ('ERROR', REMOVED, exc.VideoRemovedByUploader),
        ('ERROR', pb.ACCOUNT_TERMINATED, exc.AccountTerminated),
        ('ERROR', pb.COMMUNITY_GUIDELINES,
         exc.VideoRemovedByYouTubeForViolatingTOS),
        ('ERROR', 'Something new', exc.UnknownVideoError),
        ('LIVE_STREAM', 'Live', exc.LiveStreamError),
        ('OK', 'This live event has ended.', exc.LiveStreamEnded),
        ('OK', 'Something new', exc.UnknownVideoError),
        ('NEW_STATUS', 'Something new', exc.UnknownVideoError),
    ],
)
def test_playability_error_maps_status_and_reason(status, reason, expected):
    error = playability_error(VIDEO_ID, status, reason)
    assert type(error) is expected
    assert error.video_id == VIDEO_ID


def test_playable_video_has_no_error():
    assert playability_error(VIDEO_ID, None, '') is None


@pytest.mark.parametrize(
    ('status', 'message'),
    [
        ('ERROR', 'Unknown reason type for Error status'),
        ('OK', 'Unknown video status'),
        ('NEW_STATUS', 'Unknown video status'),
    ],
)
def test_unknown_error_keeps_status_and_reason(status, message):
    error = playability_error(VIDEO_ID, status, 'Something new')
    assert error.status == status
    assert error.reason == 'Something new'
    assert error.developer_message == message


def _youtube_with_status(status, reason, use_oauth=False):
    url = f'https://www.youtube.com/watch?v={VIDEO_ID}'
    yt = YouTube(url, use_oauth=use_oauth)
    yt._vid_info = {'playabilityStatus': {'status': status, 'reason': reason}}
    return yt


@mock.patch('pytubefix.__main__.InnerTube')
def test_check_availability_raises_mapped_error(innertube):
    innertube.return_value.require_po_token = False
    yt = _youtube_with_status('ERROR', 'This video is private')
    with pytest.raises(exc.VideoPrivate):
        yt.check_availability()


@mock.patch('pytubefix.__main__.InnerTube')
def test_check_availability_runs_age_check_with_oauth(innertube):
    innertube.return_value.require_po_token = False
    yt = _youtube_with_status(
        'AGE_CHECK_REQUIRED', 'Confirm your age', use_oauth=True)
    with mock.patch.object(YouTube, 'age_check') as age_check:
        yt.check_availability()
    age_check.assert_called_once_with()
