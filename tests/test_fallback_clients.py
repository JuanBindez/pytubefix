"""Tests for the configurable ``fallback_clients`` constructor argument."""

from pytubefix import AsyncYouTube, YouTube

URL = "https://www.youtube.com/watch?v=9bZkp7q19f0"


def test_youtube_default_fallback_clients():
    assert YouTube(URL).fallback_clients == ["TV", "IOS"]


def test_youtube_custom_fallback_clients():
    youtube = YouTube(URL, fallback_clients=["WEB", "ANDROID"])
    assert youtube.fallback_clients == ["WEB", "ANDROID"]


def test_youtube_empty_fallback_clients_disables_fallback():
    assert YouTube(URL, fallback_clients=[]).fallback_clients == []


def test_youtube_fallback_clients_are_copied():
    clients = ["WEB"]
    youtube = YouTube(URL, fallback_clients=clients)
    clients.append("IOS")
    assert youtube.fallback_clients == ["WEB"]


def test_async_youtube_default_fallback_clients():
    assert AsyncYouTube(URL).fallback_clients == ["TV", "IOS"]


def test_async_youtube_custom_fallback_clients():
    youtube = AsyncYouTube(URL, fallback_clients=["ANDROID"])
    assert youtube.fallback_clients == ["ANDROID"]
