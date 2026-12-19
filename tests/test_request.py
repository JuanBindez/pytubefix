import socket
import os
import pytest
from unittest import mock
from urllib.error import HTTPError, URLError

from pytubefix import request
from pytubefix.exceptions import MaxRetriesExceeded


@mock.patch("pytubefix.request.urlopen")
def test_streaming(mock_urlopen):
    # Given
    fake_stream_binary = [
        os.urandom(8 * 1024),
        os.urandom(8 * 1024),
        os.urandom(8 * 1024),
        None,
    ]
    mock_response = mock.Mock()
    mock_response.read.side_effect = fake_stream_binary
    mock_response.info.return_value = {"Content-Range": "bytes 200-1000/24576"}
    mock_urlopen.return_value = mock_response
    # When
    response = request.stream("http://fakeassurl.gov/streaming_test")

    count = 0

    for blob in response:
        if blob: count += len(blob)
    assert count == 24576
    assert mock_response.read.call_count == 4 + 1
@mock.patch('pytubefix.request.urlopen')
def test_timeout(mock_urlopen):
    exc = URLError(reason=socket.timeout('timed_out'))
    mock_urlopen.side_effect = exc
    generator = request.stream('http://fakeassurl.gov/timeout_test', timeout=1)
    with pytest.raises(MaxRetriesExceeded):
        next(generator)


@mock.patch("pytubefix.request.urlopen")
def test_headers(mock_urlopen):
    response = mock.Mock()
    response.info.return_value = {"content-length": "16384"}
    mock_urlopen.return_value = response
    response = request.head("http://fakeassurl.gov")
    assert response == {"content-length": "16384"}


@mock.patch("pytubefix.request.urlopen")
def test_get(mock_urlopen):
    response = mock.Mock()
    response.read.return_value = "<html></html>".encode("utf-8")
    mock_urlopen.return_value = response
    response = request.get("http://fakeassurl.gov")
    assert response == "<html></html>"


def test_get_non_http():
    with pytest.raises(ValueError):  # noqa: PT011
        request.get("file://bad")


@mock.patch("pytubefix.request.urlopen")
def test_stream_retries_on_http_5xx(mock_urlopen):
    chunk_size = request.default_range_size
    total_size = chunk_size + 1024

    first_chunk_resp = mock.Mock()
    first_chunk_resp.read.side_effect = [b"a" * chunk_size, b""]

    probe_resp = mock.Mock()
    probe_resp.info.return_value = {"Content-Length": str(total_size)}

    second_chunk_resp = mock.Mock()
    second_chunk_resp.read.side_effect = [b"b" * 1024, b""]

    http_500 = HTTPError(
        "http://fakeassurl.gov/video", 500, "Internal Server Error", {}, None
    )

    mock_urlopen.side_effect = [
        first_chunk_resp,
        probe_resp,
        http_500,
        second_chunk_resp,
    ]

    data = b"".join(
        request.stream("http://fakeassurl.gov/video", max_retries=1)
    )
    assert len(data) == total_size
    assert data[:4] == b"aaaa"
    assert data[-4:] == b"bbbb"


@mock.patch("pytubefix.request.urlopen")
def test_stream_does_not_retry_http_4xx_or_exceeded_5xx(mock_urlopen):
    http_403 = HTTPError(
        "http://fakeassurl.gov/video", 403, "Forbidden", {}, None
    )
    mock_urlopen.side_effect = [http_403]
    with pytest.raises(HTTPError) as exc_info:
        next(request.stream("http://fakeassurl.gov/video", max_retries=2))
    assert exc_info.value.code == 403
    assert mock_urlopen.call_count == 1

    mock_urlopen.reset_mock()
    err1 = HTTPError(
        "http://fakeassurl.gov/video", 500, "Internal Server Error", {}, None
    )
    err2 = HTTPError(
        "http://fakeassurl.gov/video", 500, "Internal Server Error", {}, None
    )
    mock_urlopen.side_effect = [err1, err2]
    with pytest.raises(HTTPError) as exc_info:
        next(request.stream("http://fakeassurl.gov/video", max_retries=1))
    assert exc_info.value.code == 500
    assert mock_urlopen.call_count == 2
