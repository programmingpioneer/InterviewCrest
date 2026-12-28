"""Synthetic audio container fixtures; no real microphone audio or provider calls."""
import io
import math
import struct
import unittest
import wave

from app.integrations.audio_duration import duration_seconds


def wav(seconds=1):
    output = io.BytesIO()
    with wave.open(output, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\0" * (int(seconds * 8000) * 2))
    return output.getvalue()


def ebml(identifier, payload):
    assert len(payload) < 127
    return identifier + bytes([0x80 | len(payload)]) + payload


def webm(duration=1000.0, unknown_segment=False, scale=1000000):
    header = ebml(b"\x1a\x45\xdf\xa3", ebml(b"\x42\x82", b"webm"))
    info = ebml(b"\x2a\xd7\xb1", scale.to_bytes(4, "big"))
    if duration is not None:
        info += ebml(b"\x44\x89", struct.pack(">d", duration))
    payload = ebml(b"\x15\x49\xa9\x66", info) + ebml(b"\x1f\x43\xb6\x75", ebml(b"\xe7", b"\0") + ebml(b"\xa3", b"\x81\0\0\x80\x01"))
    return header + (b"\x18\x53\x80\x67\xff" + payload if unknown_segment else ebml(b"\x18\x53\x80\x67", payload))


def box(kind, payload):
    return struct.pack(">I4s", len(payload) + 8, kind) + payload


def mp4(seconds=1.5, version=0, include_mvhd=True):
    if version == 0:
        mvhd = struct.pack(">IIII", 0, 0, 1000, int(seconds * 1000))
    elif version == 1:
        mvhd = struct.pack(">QQIQ", 0, 0, 1000, int(seconds * 1000))
    else:
        raise ValueError
    movie_header = box(b"mvhd", bytes([version, 0, 0, 0]) + mvhd + b"\0" * 80) if include_mvhd else box(b"free", b"no duration")
    return box(b"ftyp", b"M4A \0\0\0\0isom") + box(b"mdat", b"\0" * 32) + box(b"moov", movie_header)


def page(packet, granule, serial, sequence, flags):
    return b"OggS" + bytes([0, flags]) + struct.pack("<QIII", granule, serial, sequence, 0) + bytes([1, len(packet)]) + packet


def ogg(seconds=1.0, codec="opus"):
    if codec == "opus":
        pre_skip = 312
        first = b"OpusHead" + bytes([1, 1]) + struct.pack("<HIhB", pre_skip, 48000, 0, 0)
        tags = b"OpusTags" + b"\0" * 8
        samples = int(seconds * 48000) + pre_skip
    else:
        first = b"\x01vorbis" + struct.pack("<IBI", 0, 1, 44100) + b"\0" * 12 + b"\x86\x01"
        tags = b"\x03vorbis" + b"\0" * 12
        samples = int(seconds * 44100)
    return page(first, 0, 17, 0, 2) + page(tags, 0, 17, 1, 0) + page(b"\xf0\xff", samples, 17, 2, 4)


def flac(seconds=1.25):
    packed = (16000 << 44) | (15 << 36) | int(seconds * 16000)
    streaminfo = b"\x10\x00\x10\x00" + b"\0" * 6 + packed.to_bytes(8, "big") + b"\0" * 16
    return b"fLaC\x80\0\0\x22" + streaminfo + b"\xff\xf8\x00\x00"


class AudioDurationTests(unittest.TestCase):
    def test_durations(self):
        for fixture, mime, expected in (
            (wav(.5), "audio/wav", .5),
            (webm(1250), "audio/webm;codecs=opus", 1.25),
            (webm(2500, unknown_segment=True, scale=500000), "audio/webm", 1.25),
            (mp4(1.5), "audio/mp4", 1.5),
            (mp4(2.0, version=1), "audio/mp4", 2.0),
            (ogg(1.75), "audio/ogg", 1.75),
            (ogg(2.0, "vorbis"), "audio/ogg", 2.0),
            (flac(), "audio/flac", 1.25),
        ):
            with self.subTest(mime=mime, expected=expected):
                self.assertAlmostEqual(duration_seconds(fixture, mime), expected)

    def test_missing_nonfinite_zero_and_wrong_mime(self):
        cases = [
            (webm(None), "audio/webm"), (webm(float("nan")), "audio/webm"),
            (webm(float("inf")), "audio/webm"), (webm(0), "audio/webm"),
            (webm(-1), "audio/webm"), (webm(1000, scale=0), "audio/webm"),
            (mp4(1, include_mvhd=False), "audio/mp4"), (mp4(0), "audio/mp4"),
            (wav(0), "audio/wav"), (ogg(0), "audio/ogg"), (flac(0), "audio/flac"),
            (wav(), "audio/webm"), (ogg(), "text/plain"), (b"", "audio/wav"),
        ]
        for data, mime in cases:
            with self.subTest(mime=mime, length=len(data)):
                with self.assertRaises(ValueError):
                    duration_seconds(data, mime)

    def test_truncation_and_bounds(self):
        for data, mime in (
            (wav(), "audio/wav"), (webm(), "audio/webm"),
            (mp4(), "audio/mp4"), (ogg(), "audio/ogg"), (flac(), "audio/flac"),
        ):
            # FLAC frame internals are not decoded. Truncate its STREAMINFO instead.
            short = data[:30] if mime == "audio/flac" else data[:-1]
            with self.subTest(mime=mime):
                with self.assertRaises(ValueError):
                    duration_seconds(short, mime)
        with self.assertRaises(ValueError):
            duration_seconds(b"\0" * (4 * 1024 * 1024 + 1), "audio/wav")

    def test_header_limits_and_ambiguous_duration(self):
        dup = ebml(b"\x44\x89", struct.pack(">d", 1000.0))
        info = ebml(b"\x15\x49\xa9\x66", dup + dup)
        header = ebml(b"\x1a\x45\xdf\xa3", ebml(b"\x42\x82", b"webm"))
        with self.assertRaises(ValueError):
            duration_seconds(header + ebml(b"\x18\x53\x80\x67", info), "audio/webm")

        # A maliciously large header area cannot force scanning arbitrary bytes.
        padded = box(b"ftyp", b"M4A \0\0\0\0isom") + box(b"free", b"\0" * (512 * 1024))
        with self.assertRaises(ValueError):
            duration_seconds(padded + mp4(), "audio/mp4")
