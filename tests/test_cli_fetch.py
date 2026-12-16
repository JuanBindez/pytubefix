from types import SimpleNamespace
from unittest import mock

from pytubefix import cli


def test_fetch_retries_transient_download_errors(tmp_path):
    stream = mock.Mock()
    stream.default_filename = "video.mp4"
    stream.subtype = "mp4"

    def fake_download(output_path, filename, max_retries=0):
        assert max_retries > 0
        target = tmp_path / "downloaded.mp4"
        target.write_bytes(b"data")
        return str(target)

    stream.download.side_effect = fake_download

    yt = mock.Mock()
    yt.title = "Test Video"
    log = cli.Log(quiet=True)
    args = SimpleNamespace(
        itag=None,
        audio=False,
        audio_format=None,
        resolution=None,
        force=False,
        skip_existing=False,
    )

    with mock.patch("pytubefix.cli.choose", return_value=[stream]):
        dest = cli.fetch(yt, args, log, str(tmp_path), "out.mp4", False)

    assert dest.endswith("out.mp4")
    assert stream.download.call_args.kwargs["max_retries"] > 0
