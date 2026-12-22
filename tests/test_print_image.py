"""Tests for the image of a print job, against fake files."""

# pylint: disable=redefined-outer-name

from __future__ import annotations

import struct
from typing import TYPE_CHECKING

import pytest

from aiobambulab import (
    BambuLabCertificateError,
    BambuLabClient,
    BambuLabConnectionError,
    BambuLabSerialMismatchError,
)

from .conftest import ACCESS_CODE, SERIAL, CertificateAuthority
from .fake_files import FakeFiles

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    import ssl

    from .fake_printer import FakePrinter

IMAGE = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 4
OTHER_IMAGE = b"\x89PNG\r\n\x1a\nother"


@pytest.fixture(autouse=True)
def serving_printer(printer: FakePrinter) -> None:
    """Let the printer tell that it serves the image of its print job."""
    assert printer.status is not None
    printer.status["print"] |= {"fun": "41AFFF9CFF", "plate_idx": 2}


@pytest.fixture
async def files(
    printer_ssl_context: ssl.SSLContext, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[FakeFiles]:
    """Return the files of a print job of two plates."""
    images = {"Metadata/plate_1.png": OTHER_IMAGE, "Metadata/plate_2.png": IMAGE}
    async with FakeFiles(ACCESS_CODE, printer_ssl_context, images) as files:
        monkeypatch.setattr("aiobambulab.print_image.FILES_PORT", files.port)
        yield files


async def test_print_image(files: FakeFiles, client: BambuLabClient) -> None:
    """The client returns the image of the plate that is printed."""
    await client.connect()

    assert await client.print_image() == IMAGE

    # Other commands change files on the printer.
    assert [request["cmdtype"] for request in files.requests] == [4]


async def test_print_image_without_a_plate(
    files: FakeFiles, printer: FakePrinter, client: BambuLabClient
) -> None:
    """The first plate counts when the printer does not tell which it prints."""
    assert printer.status is not None
    printer.status["print"]["plate_idx"] = 0
    await client.connect()

    assert await client.print_image() == OTHER_IMAGE
    assert files.requests[0]["name"] == "Metadata/plate_1.png"


async def test_no_print_image(files: FakeFiles, client: BambuLabClient) -> None:
    """A print job without an image is not an error."""
    files.files = {}
    await client.connect()

    assert await client.print_image() is None


async def test_print_image_of_a_printer_that_does_not_serve_it(
    files: FakeFiles, printer: FakePrinter, client: BambuLabClient
) -> None:
    """The client does not ask a printer that only has a camera there."""
    assert printer.status is not None
    del printer.status["print"]["fun"]
    await client.connect()

    assert await client.print_image() is None
    assert not files.requests


async def test_print_image_while_not_connected(client: BambuLabClient) -> None:
    """The plate is not known while the printer is not connected."""
    with pytest.raises(BambuLabConnectionError, match="not connected"):
        await client.print_image()


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"files": {}, "error": -1}, "refused to send the image: -1"),
        ({"result": 5}, "refused to send the image: 5"),
        ({"checksum": "0" * 32}, "in one piece"),
        ({"files": {"Metadata/plate_2.png": b"<html>"}}, "something else than an"),
        ({"access_code": "87654321"}, "closed the connection"),
        ({"raw_answer": struct.pack("<IIII", 20_000_000, 0, 1, 0)}, "20000000 bytes"),
        ({"raw_answer": struct.pack("<IIII", 2, 0, 1, 0) + b"[]"}, "than an object"),
        ({"raw_answer": struct.pack("<IIII", 2, 0, 1, 0) + b"no"}, "Expecting value"),
        ({"raw_answer": b"short"}, "closed the connection"),
    ],
)
async def test_print_image_that_fails(
    files: FakeFiles, client: BambuLabClient, changes: dict[str, object], message: str
) -> None:
    """An image that does not arrive is an error, so the caller can try again."""
    for name, value in changes.items():
        setattr(files, name, value)
    await client.connect()

    with pytest.raises(BambuLabConnectionError, match=message):
        await client.print_image()


async def test_print_image_that_is_too_large(
    files: FakeFiles, client: BambuLabClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The client does not keep more than an image in memory."""
    monkeypatch.setattr("aiobambulab.print_image._MAX_SIZE", 1000)
    await client.connect()

    with pytest.raises(BambuLabConnectionError, match="more than an image"):
        await client.print_image()
    assert files.requests


async def test_print_image_in_time(
    files: FakeFiles, printer: FakePrinter, ssl_context: ssl.SSLContext
) -> None:
    """The client does not wait forever for an image."""
    files.silent = True
    async with BambuLabClient(
        "127.0.0.1",
        SERIAL,
        ACCESS_CODE,
        port=printer.port,
        ssl_context=ssl_context,
        timeout=0.5,
    ) as client:
        with pytest.raises(BambuLabConnectionError, match="in time"):
            await client.print_image()


async def test_print_image_of_an_unreachable_port(
    client: BambuLabClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A printer that does not listen for this is an error."""
    monkeypatch.setattr("aiobambulab.print_image.FILES_PORT", 1)
    await client.connect()

    with pytest.raises(BambuLabConnectionError):
        await client.print_image()


@pytest.mark.parametrize("other_serial", [True, False])
async def test_print_image_with_another_certificate(
    client: BambuLabClient,
    ca: CertificateAuthority,
    other_ca: CertificateAuthority,
    monkeypatch: pytest.MonkeyPatch,
    other_serial: bool,  # noqa: FBT001
) -> None:
    """The access code only goes to the printer itself."""
    context = ca.issue("OTHER") if other_serial else other_ca.issue(SERIAL)
    error = BambuLabSerialMismatchError if other_serial else BambuLabCertificateError
    async with FakeFiles(ACCESS_CODE, context, {}) as files:
        monkeypatch.setattr("aiobambulab.print_image.FILES_PORT", files.port)
        await client.connect()

        with pytest.raises(error):
            await client.print_image()
