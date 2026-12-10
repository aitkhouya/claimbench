"""Tiny TCP-to-Unix-socket forwarder used by Docker Compose.

The lab container runs with ``network_mode: none``: it has no network interface at all, so it
can neither be reached from nor reach anything over the network. It listens on a Unix socket
in a shared tmpfs volume. This forwarder is the only published port (Compose publishes it on
127.0.0.1 only) and copies bytes to that one socket. It does nothing else.
"""

from __future__ import annotations

import asyncio
import contextlib

import click

from claimbench.lab.server import check_bind


async def _pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except (ConnectionError, asyncio.IncompleteReadError):
        pass
    finally:
        with contextlib.suppress(Exception):
            writer.close()


async def _serve(listen_host: str, listen_port: int, upstream_uds: str) -> None:
    async def handle(cr: asyncio.StreamReader, cw: asyncio.StreamWriter) -> None:
        try:
            ur, uw = await asyncio.wait_for(asyncio.open_unix_connection(upstream_uds), timeout=5)
        except (OSError, TimeoutError):
            cw.close()
            return
        await asyncio.gather(_pipe(cr, uw), _pipe(ur, cw))

    server = await asyncio.start_server(handle, listen_host, listen_port)
    async with server:
        await server.serve_forever()


@click.command()
@click.option("--listen-host", default="0.0.0.0")  # noqa: S104 - container only, checked by check_bind
@click.option("--listen-port", type=int, default=18080)
@click.option("--upstream-uds", default="/run/claimbench/lab.sock", show_default=True)
def main(listen_host: str, listen_port: int, upstream_uds: str) -> None:
    check_bind(listen_host)
    asyncio.run(_serve(listen_host, listen_port, upstream_uds))


if __name__ == "__main__":
    main()
