"""The image of the model of a print job, which the printer has in its memory.

The printer serves the files of its print job over a connection of its own.
That connection can also change files. This module only reads the image.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import ssl
import struct
from typing import Any, Final

from .const import FILES_PORT, MQTT_USERNAME
from .exceptions import BambuLabConnectionError
from .tls import certificate_error

_LOGIN: Final = 0x0101013F
_CONTROL: Final = 0x0102013F
_TYPE_SETUP: Final = 12291
_TYPE_REQUEST: Final = 12289
_COMMAND_DOWNLOAD: Final = 4
_SEQUENCE: Final = 1

_RESULT_OK: Final = 0
_RESULT_CONTINUES: Final = 1
# The print job has no such file, or no such plate.
_NOT_FOUND: Final = frozenset({-2, -3})

_HEADER: Final = struct.Struct("<IIII")
# An image is about 40 kB. Anything far beyond that is not an image.
_MAX_SIZE: Final = 10_000_000
_PNG_START: Final = b"\x89PNG\r\n\x1a\n"


def _json(value: dict[str, Any]) -> bytes:
    return json.dumps(value, separators=(",", ":")).encode()


def _split(payload: bytes) -> tuple[dict[str, Any], bytes]:
    """Split what the printer sent into its JSON and the data that follows it."""
    # Each byte becomes one character, so the end of the JSON is right for both.
    message, end = json.JSONDecoder().raw_decode(payload.decode("latin-1"))
    if not isinstance(message, dict):
        msg = "The printer sent something else than an object"
        raise TypeError(msg)
    return message, payload[end:].removeprefix(b"\n\n")


class _Connection:
    """A connection to the files of the printer."""

    def __init__(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        self._reader = reader
        self._writer = writer
        self._number = 0

    async def send(self, kind: int, payload: bytes) -> None:
        """Send one message, with its header."""
        self._number += 1
        self._writer.write(_HEADER.pack(len(payload), kind, self._number, 0) + payload)
        await self._writer.drain()

    async def receive(self) -> bytes:
        """Return the next message, without its header."""
        size, *_ = _HEADER.unpack(await self._reader.readexactly(_HEADER.size))
        if size > _MAX_SIZE:
            msg = f"The printer announced {size} bytes"
            raise ValueError(msg)
        return await self._reader.readexactly(size)

    async def log_in(self, access_code: str) -> None:
        """Log in, and set the connection up for requests."""
        credentials = struct.pack("8s8s", MQTT_USERNAME.encode(), access_code.encode())
        await self.send(_LOGIN, credentials)
        await self.receive()
        setup = {
            "t_av": 1,
            "mtype": _TYPE_REQUEST,
            "peer_t": 3,
            "pid": "00000001",
            "ver": "02.03.00.00",
        }
        await self.send(
            _CONTROL, _json({"sequence": 0, "mtype": _TYPE_SETUP, "req": setup})
        )
        await self.receive()

    async def download(self, name: str) -> bytes | None:
        """Return a file of the print job, or None when it does not have it."""
        file_request = _json(
            {
                "sequence_id": 1,
                "version": 1,
                "peer_host": "studio",
                "command": "get_project_file",
                "file_rel_path": name,
            }
        )
        request = {
            "mtype": _TYPE_REQUEST,
            "cmdtype": _COMMAND_DOWNLOAD,
            "sequence": _SEQUENCE,
            "req": {
                "path": "mem:/16",
                "offset": 0,
                "mem_dl_param_size": len(file_request),
            },
        }
        await self.send(_CONTROL, _json(request) + b"\n\n" + file_request)

        data = bytearray()
        answer_size = 0
        while True:
            message, part = _split(await self.receive())
            if message.get("sequence") != _SEQUENCE or "result" not in message:
                continue
            data += part
            if len(data) > _MAX_SIZE:
                msg = "The printer sent more than an image"
                raise ValueError(msg)
            reply = message.get("reply") or {}
            answer_size = answer_size or reply.get("mem_dl_param_size", 0)
            if message["result"] != _RESULT_CONTINUES:
                break

        # An answer to the request comes before the file itself.
        answer = json.loads(data[:answer_size]) if answer_size else {}
        content = bytes(data[answer_size:])
        if (error := answer.get("err_no", 0)) in _NOT_FOUND:
            return None
        if error or message["result"] != _RESULT_OK:
            msg = f"The printer refused to send the image: {error or message['result']}"
            raise ValueError(msg)
        checksum = hashlib.md5(content, usedforsecurity=False).hexdigest()
        if reply.get("file_md5", checksum).lower() != checksum:
            msg = "The image did not arrive in one piece"
            raise ValueError(msg)
        return content


async def _download(
    host: str, serial: str, access_code: str, context: ssl.SSLContext, plate: int
) -> bytes | None:
    reader, writer = await asyncio.open_connection(
        host, FILES_PORT, ssl=context, server_hostname=serial
    )
    try:
        connection = _Connection(reader, writer)
        await connection.log_in(access_code)
        image = await connection.download(f"Metadata/plate_{plate}.png")
    finally:
        writer.close()
    if image is not None and not image.startswith(_PNG_START):
        msg = "The printer sent something else than an image"
        raise ValueError(msg)
    return image


async def download_print_image(  # noqa: PLR0913  # pylint: disable=too-many-arguments
    host: str,
    serial: str,
    access_code: str,
    context: ssl.SSLContext,
    plate: int,
    *,
    timeout: float,  # noqa: ASYNC109
) -> bytes | None:
    """Return the image of a plate of the print job, or None if there is none."""
    try:
        async with asyncio.timeout(timeout):
            return await _download(host, serial, access_code, context, plate)
    except ssl.SSLCertVerificationError as err:
        raise certificate_error(err) from err
    except TimeoutError as err:
        msg = "The printer did not send the image in time"
        raise BambuLabConnectionError(msg) from err
    except asyncio.IncompleteReadError as err:
        msg = "The printer closed the connection to its files"
        raise BambuLabConnectionError(msg) from err
    except (OSError, ValueError, TypeError, AttributeError) as err:
        raise BambuLabConnectionError(str(err)) from err
