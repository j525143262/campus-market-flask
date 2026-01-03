from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass


@dataclass(frozen=True)
class HostPort:
    host: str
    port: int


async def _pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while True:
            data = await reader.read(65536)
            if not data:
                break
            writer.write(data)
            await writer.drain()
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass


async def _handle_client(client_reader: asyncio.StreamReader, client_writer: asyncio.StreamWriter, target: HostPort) -> None:
    try:
        target_reader, target_writer = await asyncio.open_connection(target.host, target.port)
    except Exception:
        try:
            client_writer.close()
            await client_writer.wait_closed()
        except Exception:
            pass
        return

    await asyncio.gather(
        _pipe(client_reader, target_writer),
        _pipe(target_reader, client_writer),
        return_exceptions=True,
    )


def _parse_hostport(value: str) -> HostPort:
    value = value.strip()
    if ":" not in value:
        raise argparse.ArgumentTypeError("expected HOST:PORT")
    host, port_s = value.rsplit(":", 1)
    host = host.strip() or "127.0.0.1"
    try:
        port = int(port_s)
    except ValueError as e:
        raise argparse.ArgumentTypeError("invalid PORT") from e
    if not (1 <= port <= 65535):
        raise argparse.ArgumentTypeError("PORT out of range")
    return HostPort(host=host, port=port)


async def _main() -> int:
    parser = argparse.ArgumentParser(description="Tiny TCP proxy (useful when Docker/Nginx is unavailable).")
    parser.add_argument("--listen", type=_parse_hostport, default=HostPort("127.0.0.1", 8084))
    parser.add_argument("--target", type=_parse_hostport, default=HostPort("127.0.0.1", 3004))
    args = parser.parse_args()

    server = await asyncio.start_server(
        lambda r, w: _handle_client(r, w, args.target),
        host=args.listen.host,
        port=args.listen.port,
    )

    async with server:
        await server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_main()))

