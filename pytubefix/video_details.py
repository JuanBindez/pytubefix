"""Pure readers for the JSON that YouTube's player and next endpoints return.

:class:`YouTube <pytubefix.__main__.YouTube>` fetches the data; the functions
here only walk it. None of them make a request, so they can be tested with a
plain dict. A missing key raises ``KeyError`` (or ``IndexError``) exactly as
the inline lookups did before, so callers keep their error handling.
"""

from typing import Any, Callable, Dict, List, Optional

JsonDict = Dict[str, Any]

CHAPTER_MARKER_KEYS = ('DESCRIPTION_CHAPTERS', 'AUTO_CHAPTERS')
KEY_MOMENTS_MARKER = 'MARKER_TYPE_TIMESTAMPS'
HEATMAP_MARKER = 'MARKER_TYPE_HEATMAP'


def digits(text: str) -> str:
    """Keep only the digits of a localised count.

    Args:
        text: A count as YouTube shows it, such as ``'1,234 views'``.

    Returns:
        The digits alone, such as ``'1234'``.
    """
    return ''.join(char for char in text if char.isdigit())


def durations(starts: List[int], last_end: Callable[[], int]) -> List[int]:
    """Compute how long each segment lasts.

    Each segment runs up to the next start; the last one runs up to
    ``last_end()``.

    Args:
        starts: Segment start times in seconds, in order.
        last_end: Returns the end of the last segment. It is a callable
            because the video length may need a request; it is called
            once, and only when there is at least one segment.

    Returns:
        One duration in seconds per start.
    """
    ends = starts[1:] + ([last_end()] if starts else [])
    return [end - start for start, end in zip(starts, ends)]


def chapter_markers(initial_data: JsonDict) -> List[JsonDict]:
    """Find the chapter list in ytInitialData.

    Args:
        initial_data: The page's ytInitialData.

    Returns:
        The raw chapters, or an empty list when the video has none.

    Raises:
        KeyError: The player bar has no markers map.
    """
    overlay = initial_data['playerOverlays']['playerOverlayRenderer']
    player_bar = overlay['decoratedPlayerBarRenderer'][
        'decoratedPlayerBarRenderer']['playerBar']
    markers_map = player_bar['multiMarkersPlayerBarRenderer']['markersMap']
    for marker in markers_map:
        if marker['key'].upper() in CHAPTER_MARKER_KEYS:
            return marker['value']['chapters']
    return []


def chapter_starts(chapters: List[JsonDict]) -> List[int]:
    """Read the start of each chapter.

    Args:
        chapters: Raw chapters from :func:`chapter_markers`.

    Returns:
        Start times in whole seconds.
    """
    return [
        int(c['chapterRenderer']['timeRangeStartMillis'] / 1000)
        for c in chapters
    ]


def macro_markers(
        initial_data: JsonDict, marker_type: str
) -> Optional[List[JsonDict]]:
    """Find one macro marker list (key moments, heatmap) in ytInitialData.

    Args:
        initial_data: The page's ytInitialData.
        marker_type: :data:`KEY_MOMENTS_MARKER` or :data:`HEATMAP_MARKER`.

    Returns:
        The raw markers, or None when the video has no list of that type.

    Raises:
        KeyError: ytInitialData has no entity mutations.
    """
    updates = initial_data['frameworkUpdates']['entityBatchUpdate']
    for mutation in updates['mutations']:
        markers_list = (
            mutation.get('payload', {})
            .get('macroMarkersListEntity', {})
            .get('markersList', {})
        )
        if markers_list.get('markerType') == marker_type:
            return mutation['payload']['macroMarkersListEntity'][
                'markersList']['markers']
    return None


def key_moment_starts(markers: List[JsonDict]) -> List[int]:
    """Read the start of each key moment.

    Args:
        markers: Raw key-moment markers from :func:`macro_markers`.

    Returns:
        Start times in whole seconds.
    """
    return [int(m['startMillis']) // 1000 for m in markers]


def heatmap_points(markers: List[JsonDict]) -> List[Dict[str, float]]:
    """Convert heatmap markers to seconds and intensities.

    Args:
        markers: Raw heatmap markers from :func:`macro_markers`.

    Returns:
        One dict per marker with ``start_seconds``, ``duration`` and
        ``norm_intensity``.
    """
    return [
        {
            'start_seconds': int(m['startMillis']) / 1000,
            'duration': int(m['durationMillis']) / 1000,
            'norm_intensity': float(m['intensityScoreNormalized']),
        }
        for m in markers
    ]


def engagement_items(vid_details: JsonDict) -> Optional[List[JsonDict]]:
    """Find the structured-description items (OAuth/TV responses).

    Args:
        vid_details: The `next` endpoint response.

    Returns:
        The items of the first panel that has them, or None.
    """
    for panel in vid_details.get('engagementPanels', []):
        try:
            return panel['engagementPanelSectionListRenderer']['content'][
                'structuredDescriptionContentRenderer']['items']
        except KeyError:
            continue
    return None


def title_from_next(vid_details: JsonDict) -> Optional[str]:
    """Read the title from the `next` endpoint.

    Some clients return no title from the `player` endpoint, so the title
    is looked up in the single-column (TV, YouTube Music) or two-column
    layout instead.

    Args:
        vid_details: The `next` endpoint response.

    Returns:
        The title, or None when neither known layout carries it.

    Raises:
        KeyError: The response has no ``contents``, or a known layout is
            missing an expected key.
    """
    root = vid_details['contents']
    if 'singleColumnWatchNextResults' in root:
        section = root['singleColumnWatchNextResults']['results']['results'][
            'contents'][0]['itemSectionRenderer']
        contents = section['contents'][0]
        if 'videoMetadataRenderer' in contents:
            return contents['videoMetadataRenderer']['title']['runs'][0][
                'text']
        # JSON tree for titles in videos available on YouTube music
        return contents['musicWatchMetadataRenderer']['title']['simpleText']
    # The type of video with this structure is not yet known.
    # First reported in: https://github.com/JuanBindez/pytubefix/issues/351
    if 'twoColumnWatchNextResults' in root:
        results = root['twoColumnWatchNextResults']['results']['results']
        for item in results['contents']:
            if 'videoPrimaryInfoRenderer' in item:
                return item['videoPrimaryInfoRenderer']['title']['runs'][0][
                    'text']
    return None


def _first_renderer(
        contents: List[JsonDict], renderer: str
) -> Optional[JsonDict]:
    """Return the first ``renderer`` among the watch-next contents.

    Args:
        contents: Items from ``YouTube.vid_details_content()``.
        renderer: The renderer key to look for.

    Returns:
        The renderer's dict, or None when no item has it.
    """
    return next((c[renderer] for c in contents if renderer in c), None)


def view_count_text(contents: List[JsonDict]) -> Optional[str]:
    """Read the view count text from the watch-next contents.

    Args:
        contents: Items from ``YouTube.vid_details_content()``.

    Returns:
        Text such as ``'1,234 views'``, or None without a primary info
        renderer.

    Raises:
        KeyError: The primary info renderer has no view count.
    """
    primary = _first_renderer(contents, 'videoPrimaryInfoRenderer')
    if primary is None:
        return None
    return primary['viewCount']['videoViewCountRenderer']['viewCount'][
        'simpleText']


def likes_text(contents: List[JsonDict]) -> Optional[str]:
    """Read the like button's accessibility text.

    Args:
        contents: Items from ``YouTube.vid_details_content()``.

    Returns:
        Text that contains the like count, or None without a primary info
        renderer.

    Raises:
        KeyError: The like button is missing.
        IndexError: The menu has no buttons.
    """
    primary = _first_renderer(contents, 'videoPrimaryInfoRenderer')
    if primary is None:
        return None
    buttons = primary['videoActions']['menuRenderer']['topLevelButtons']
    like_button = buttons[0]['segmentedLikeDislikeButtonViewModel'][
        'likeButtonViewModel']['likeButtonViewModel']
    toggle = like_button['toggleButtonViewModel']['toggleButtonViewModel']
    return toggle['defaultButtonViewModel']['buttonViewModel'][
        'accessibilityText']


def secondary_description(contents: List[JsonDict]) -> Optional[str]:
    """Read the description from the TV client's `next` layout.

    Args:
        contents: Items from ``YouTube.vid_details_content()``.

    Returns:
        The description, or None without a secondary info renderer.

    Raises:
        KeyError: The secondary info renderer has no description.
    """
    secondary = _first_renderer(contents, 'videoSecondaryInfoRenderer')
    if secondary is None:
        return None
    return secondary['attributedDescription']['content']
