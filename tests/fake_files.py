"""Fake files: what a printer serves the files of its print job on."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import struct
from typing import TYPE_CHECKING, Any, Self

if TYPE_CHECKING:
    import ssl
    from types import TracebackType

LOGIN = 0x0101013F
CONTROL = 0x0102013F


class FakeFiles:
    """The files of a print job, served on localhost."""

    def __init__(
        self, access_code: str, ssl_context: ssl.SSLContext, files: dict[str, bytes]
    ) -> None:
        """Initialize the files, by their name in the print job."""
        self.access_code = access_code
        self.files = files
        self.requests: list[dict[str, Any]] = []
        # What to answer other than a real printer would.
        self.error = -3
        self.result = 0
        self.checksum: str | None = None
        self.raw_answer: bytes | None = None
        self.silent = False
        self.port = 0
        self._ssl_context = ssl_context
        self._server: asyncio.Server | None = None

    async def __aenter__(self) -> Self:
        """Start to serve."""
        self._server = await asyncio.start_server(
            self._handle_client, "127.0.0.1", 0, ssl=self._ssl_context
        )
        self.port = self._server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Stop to serve."""
        assert self._server is not None
        self._server.close()
        await self._server.wait_closed()

    @staticmethod
    async def _receive(reader: asyncio.StreamReader) -> tuple[int, bytes]:
        size, kind, _, _ = struct.unpack("<IIII", await reader.readexactly(16))
        return kind, await reader.readexactly(size)

    @staticmethod
    def _send(
        writer: asyncio.StreamWriter, message: dict[str, Any], data: bytes = b""
    ) -> None:
        payload = json.dumps(message).encode() + (b"\n\n" + data if data else b"")
        writer.write(struct.pack("<IIII", len(payload), CONTROL, 1, 0) + payload)

    async def _handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Log a client in, and answer its request for a file."""
        try:
            kind, login = await self._receive(reader)
            if (kind, login) != (LOGIN, b"bblp\0\0\0\0" + self.access_code.encode()):
                return
            self._send(writer, {"result": 0})
            kind, setup = await self._receive(reader)
            assert (kind, json.loads(setup)["mtype"]) == (CONTROL, 12291)
            self._send(writer, {"sequence": 0, "result": 0})
            _, payload = await self._receive(reader)
            if self.silent:
                await reader.read()
            elif self.raw_answer is not None:
                writer.write(self.raw_answer)
            else:
                self._answer(writer, payload)
            await writer.drain()
        except (asyncio.IncompleteReadError, OSError):
            pass
        finally:
            writer.close()
            with contextlib.suppress(OSError):
                await writer.wait_closed()

    def _answer(self, writer: asyncio.StreamWriter, payload: bytes) -> None:
        """Send a file in two parts, after something that is not about it."""
        head, _, tail = payload.partition(b"\n\n")
        request = json.loads(head)
        assert request["req"]["mem_dl_param_size"] == len(tail)
        name = json.loads(tail)["file_rel_path"]
        self.requests.append(request | {"name": name})
        content = self.files.get(name)
        error = self.error if content is None else 0
        answer = json.dumps({"err_no": error}).encode()
        content = content or b""
        middle = len(content) // 2
        sequence = request["sequence"]
        self._send(writer, {"sequence": sequence + 1, "result": 0}, b"other")
        self._send(
            writer,
            {
                "sequence": sequence,
                "result": 1,
                "reply": {"mem_dl_param_size": len(answer)},
            },
            answer + content[:middle],
        )
        checksum = self.checksum or hashlib.md5(content).hexdigest()  # noqa: S324
        self._send(
            writer,
            {
                "sequence": sequence,
                "result": self.result,
                "reply": {"file_md5": checksum},
            },
            content[middle:],
        )
