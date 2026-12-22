"""Map a playabilityStatus (status, reason) pair to the exception it means.

:meth:`YouTube.check_availability
<pytubefix.__main__.YouTube.check_availability>` used to hold this table as
one long chain of branches. Keeping it here as data makes it testable without
a network call and lets a new YouTube message be added in one place.
"""

from typing import Callable, Dict, List, Optional, Tuple

from pytubefix import exceptions

# A rule is (how to match, the text, the exception to build). 'equals'
# compares the whole reason, 'contains' looks for the text inside it. Rules
# are tried in order and the first match wins, so keep the more specific
# messages first.
ExceptionFactory = Callable[[str, str], exceptions.PytubeFixError]
Rule = Tuple[str, str, ExceptionFactory]

MEMBERS_ONLY = (
    'Join this channel to get access to members-only content '
    'like this video, and other exclusive perks.'
)
MEMBERS_ONLY_SHORT = (
    'Join this channel to get access to members-only content '
    'and other exclusive perks.'
)
AGE_CHECK_ACCOUNT = (
    'Sorry, something is wrong. This video may be inappropriate for some '
    'users. Sign in to your primary account to confirm your age.'
)
ACCOUNT_TERMINATED = (
    'This video is no longer available because the YouTube account '
    'associated with this video has been terminated.'
)
COMMUNITY_GUIDELINES = (
    "This video has been removed for violating YouTube's "
    'Community Guidelines'
)


def _plain(error_class) -> ExceptionFactory:
    """Build ``error_class`` from the video id alone.

    Args:
        error_class: An exception class whose constructor takes
            ``video_id``.

    Returns:
        A factory that ignores the reason.
    """
    return lambda video_id, _: error_class(video_id=video_id)


def _with_reason(error_class) -> ExceptionFactory:
    """Build ``error_class`` from the video id and the reason.

    Args:
        error_class: An exception class whose constructor takes
            ``video_id`` and ``reason``.

    Returns:
        A factory that passes the reason on.
    """
    return lambda video_id, reason: error_class(
        video_id=video_id, reason=reason
    )


def _unknown(status: str, developer_message: str) -> ExceptionFactory:
    """Build an :class:`UnknownVideoError` for an unrecognised status.

    Args:
        status: The playability status to record on the error.
        developer_message: The hint logged for the bug report.

    Returns:
        A factory for :class:`UnknownVideoError`.
    """
    return lambda video_id, reason: exceptions.UnknownVideoError(
        video_id=video_id,
        status=status,
        reason=reason,
        developer_message=developer_message,
    )


UNPLAYABLE_RULES: List[Rule] = [
    ('equals', MEMBERS_ONLY, _plain(exceptions.MembersOnly)),
    ('contains', MEMBERS_ONLY_SHORT, _plain(exceptions.MembersOnly)),
    ('equals', 'This live stream recording is not available.',
     _plain(exceptions.RecordingUnavailable)),
    ('equals', AGE_CHECK_ACCOUNT,
     _plain(exceptions.AgeCheckRequiredAccountError)),
    ('equals',
     'The uploader has not made this video available in your country',
     _plain(exceptions.VideoRegionBlocked)),
    ('contains', 'blocked it in your country on copyright grounds',
     _with_reason(exceptions.VideoBlockedByCopyright)),
]

LOGIN_REQUIRED_RULES: List[Rule] = [
    ('equals', 'Sign in to confirm your age',
     _plain(exceptions.AgeRestrictedError)),
    ('equals', 'Sign in to confirm you’re not a bot',
     _plain(exceptions.BotDetection)),
]

ERROR_RULES: List[Rule] = [
    ('equals', 'Video unavailable', _plain(exceptions.VideoUnavailable)),
    ('equals', 'This video is private', _plain(exceptions.VideoPrivate)),
    ('equals', 'This video is unavailable',
     _plain(exceptions.VideoUnavailable)),
    ('equals', 'This video has been removed by the uploader',
     _with_reason(exceptions.VideoRemovedByUploader)),
    ('equals', ACCOUNT_TERMINATED,
     _with_reason(exceptions.AccountTerminated)),
    ('equals', COMMUNITY_GUIDELINES,
     _with_reason(exceptions.VideoRemovedByYouTubeForViolatingTOS)),
]

OK_RULES: List[Rule] = [
    ('equals', 'This live event has ended.',
     _with_reason(exceptions.LiveStreamEnded)),
]


def _matches(how: str, text: str, reason: str) -> bool:
    """Tell whether ``reason`` matches one rule's text.

    Args:
        how: ``'equals'`` for a whole-message match, ``'contains'`` for a
            substring match.
        text: The rule's message.
        reason: The reason YouTube returned.

    Returns:
        True when the rule applies.
    """
    return reason == text if how == 'equals' else text in reason


def _from_rules(
        rules: List[Rule], fallback: ExceptionFactory
) -> ExceptionFactory:
    """Combine an ordered rule list and a fallback into one factory.

    Args:
        rules: Rules tried in order; the first match builds the error.
        fallback: Builds the error when no rule matches.

    Returns:
        A factory that always returns an exception.
    """
    def resolve(video_id: str, reason: str) -> exceptions.PytubeFixError:
        for how, text, build in rules:
            if _matches(how, text, reason):
                return build(video_id, reason)
        return fallback(video_id, reason)
    return resolve


RESOLVERS: Dict[str, ExceptionFactory] = {
    'UNPLAYABLE': _from_rules(
        UNPLAYABLE_RULES, _plain(exceptions.VideoUnavailable)),
    'LOGIN_REQUIRED': _from_rules(
        LOGIN_REQUIRED_RULES, _with_reason(exceptions.LoginRequired)),
    'AGE_CHECK_REQUIRED': _plain(exceptions.AgeCheckRequiredError),
    'LIVE_STREAM_OFFLINE': _with_reason(exceptions.LiveStreamOffline),
    'ERROR': _from_rules(
        ERROR_RULES,
        _unknown('ERROR', 'Unknown reason type for Error status')),
    'LIVE_STREAM': _plain(exceptions.LiveStreamError),
    'OK': _from_rules(OK_RULES, _unknown('OK', 'Unknown video status')),
}


def playability_error(
        video_id: str, status: Optional[str], reason: str
) -> Optional[exceptions.PytubeFixError]:
    """Return the exception that a playability status and reason stand for.

    ``AGE_CHECK_REQUIRED`` maps to :class:`AgeCheckRequiredError` here; a
    caller with an OAuth session can run the age check instead of raising.

    Args:
        video_id: The video the status belongs to.
        status: ``playabilityStatus.status``, or None when the response
            has none.
        reason: One reason or message from the same status.

    Returns:
        The exception to raise, or None when the video is playable as far
        as this status tells (``status`` is None).
    """
    if status is None:
        return None
    resolve = RESOLVERS.get(status, _unknown(status, 'Unknown video status'))
    return resolve(video_id, reason)
