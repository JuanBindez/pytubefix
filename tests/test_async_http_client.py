import asyncio

from aiohttp import web

from pytubefix.async_http_client import AsyncHTTPClient


async def _get_with_long_header(header_size):
    async def handler(request):
        return web.Response(text="ok", headers={"X-Long": "a" * header_size})

    app = web.Application()
    app.router.add_get("/", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]

    client = AsyncHTTPClient()
    try:
        return await client.get(f"http://127.0.0.1:{port}/")
    finally:
        await client.close()
        await runner.cleanup()


def test_get_accepts_header_larger_than_aiohttp_default():
    # aiohttp rejects header fields over 8190 bytes by default (#699).
    assert asyncio.run(_get_with_long_header(12000)) == "ok"
