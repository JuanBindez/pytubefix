import pytest

import pytubefix.exceptions as exc
from pytubefix import YouTube
from pytubefix import video_details as vd


def _chapters_initial_data(key, chapters):
    markers_map = [
        {'key': 'OTHER', 'value': {}},
        {'key': key, 'value': {'chapters': chapters}},
    ]
    player_bar = {
        'multiMarkersPlayerBarRenderer': {'markersMap': markers_map}}
    decorated = {'decoratedPlayerBarRenderer': {'playerBar': player_bar}}
    return {'playerOverlays': {'playerOverlayRenderer': {
        'decoratedPlayerBarRenderer': decorated}}}


def _macro_initial_data(marker_type, markers):
    markers_list = {'markerType': marker_type, 'markers': markers}
    payload = {'macroMarkersListEntity': {'markersList': markers_list}}
    mutations = [{'payload': {}}, {'payload': payload}]
    return {'frameworkUpdates': {
        'entityBatchUpdate': {'mutations': mutations}}}


def _primary(renderer):
    return {'videoPrimaryInfoRenderer': renderer}


def _title_runs(text):
    return {'title': {'runs': [{'text': text}]}}


def test_digits_keeps_only_digits():
    assert vd.digits('1,234,567 views') == '1234567'


def test_durations_run_to_next_start_and_last_end():
    assert vd.durations([0, 10, 25], lambda: 40) == [10, 15, 15]


def test_durations_of_nothing_never_asks_for_the_end():
    def last_end():
        raise AssertionError('not needed')
    assert vd.durations([], last_end) == []


@pytest.mark.parametrize('key', ['DESCRIPTION_CHAPTERS', 'auto_chapters'])
def test_chapter_markers_finds_either_chapter_kind(key):
    chapters = [{'chapterRenderer': {'timeRangeStartMillis': 1500}}]
    data = _chapters_initial_data(key, chapters)
    assert vd.chapter_markers(data) == chapters
    assert vd.chapter_starts(chapters) == [1]


def test_chapter_markers_empty_without_chapters():
    data = _chapters_initial_data('OTHER_KIND', [{}])
    assert vd.chapter_markers(data) == []


def test_macro_markers_by_type():
    markers = [{
        'startMillis': '61000',
        'durationMillis': '2000',
        'intensityScoreNormalized': '0.5',
    }]
    data = _macro_initial_data(vd.HEATMAP_MARKER, markers)
    assert vd.macro_markers(data, vd.HEATMAP_MARKER) == markers
    assert vd.macro_markers(data, vd.KEY_MOMENTS_MARKER) is None
    assert vd.key_moment_starts(markers) == [61]
    assert vd.heatmap_points(markers) == [
        {'start_seconds': 61.0, 'duration': 2.0, 'norm_intensity': 0.5}]


def test_engagement_items_skips_other_panels():
    items = [{'videoDescriptionHeaderRenderer': {}}]
    structured = {'structuredDescriptionContentRenderer': {'items': items}}
    details = {'engagementPanels': [
        {'engagementPanelSectionListRenderer': {'content': {}}},
        {'engagementPanelSectionListRenderer': {'content': structured}},
    ]}
    assert vd.engagement_items(details) == items
    assert vd.engagement_items({}) is None


def test_title_from_single_column_layouts():
    def single(content):
        section = {'itemSectionRenderer': {'contents': [content]}}
        results = {'results': {'results': {'contents': [section]}}}
        return {'contents': {'singleColumnWatchNextResults': results}}
    video = {'videoMetadataRenderer': _title_runs('A')}
    music = {'musicWatchMetadataRenderer': {'title': {'simpleText': 'B'}}}
    assert vd.title_from_next(single(video)) == 'A'
    assert vd.title_from_next(single(music)) == 'B'


def test_title_from_two_column_layout():
    contents = [{'other': {}}, _primary(_title_runs('C'))]
    results = {'results': {'results': {'contents': contents}}}
    details = {'contents': {'twoColumnWatchNextResults': results}}
    assert vd.title_from_next(details) == 'C'
    assert vd.title_from_next({'contents': {}}) is None


def _watch_next_contents():
    text = 'like this video along with 1,234 other people'
    toggle = {'defaultButtonViewModel': {
        'buttonViewModel': {'accessibilityText': text}}}
    like_vm = {'toggleButtonViewModel': {'toggleButtonViewModel': toggle}}
    segmented = {'likeButtonViewModel': {'likeButtonViewModel': like_vm}}
    buttons = [{'segmentedLikeDislikeButtonViewModel': segmented}]
    views = {'videoViewCountRenderer': {
        'viewCount': {'simpleText': '5,678 views'}}}
    description = {'attributedDescription': {'content': 'desc'}}
    return [
        {'videoSecondaryInfoRenderer': description},
        _primary({
            'viewCount': views,
            'videoActions': {'menuRenderer': {'topLevelButtons': buttons}},
        }),
    ]


def test_view_likes_and_description_from_contents():
    contents = _watch_next_contents()
    assert vd.view_count_text(contents) == '5,678 views'
    assert vd.digits(vd.likes_text(contents)) == '1234'
    assert vd.secondary_description(contents) == 'desc'


def test_readers_return_none_without_renderers():
    assert vd.view_count_text([]) is None
    assert vd.likes_text([]) is None
    assert vd.secondary_description([]) is None


def test_likes_is_empty_when_details_payload_is_missing():
    """#595: a video without a `next` payload must not crash a Channel."""
    yt = YouTube('https://www.youtube.com/watch?v=9bZkp7q19f0')
    yt.vid_details = {'responseContext': {}}
    with pytest.raises(exc.PytubeFixError):
        yt.vid_details_content()
    assert yt.likes == ''
