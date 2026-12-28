"""Bounded audio-container duration checks, independent of client-reported timing.

This is a metadata/container validator, not a compressed-audio decoder. A
maliciously altered compressed stream can misrepresent its duration. Callers
must also enforce byte, turn, and provider quotas independently and cross-check
provider duration when available. Unsupported or ambiguous containers fail closed.
"""
from __future__ import annotations

import math
import struct

MAX_AUDIO_BYTES = 4 * 1024 * 1024
MAX_HEADER_BYTES = 512 * 1024
MAX_ELEMENTS = 4096

_AUDIO_MIME = {
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/wave": "wav",
    "audio/webm": "webm",
    "audio/x-matroska": "webm",
    "audio/mp4": "mp4",
    "audio/m4a": "mp4",
    "audio/x-m4a": "mp4",
    "audio/ogg": "ogg",
    "audio/flac": "flac",
    "audio/x-flac": "flac",
}


def _require(condition: bool) -> None:
    if not condition:
        raise ValueError("Invalid or unsupported audio container")


def _duration_wav(data: bytes) -> float:
    _require(len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE")
    _require(int.from_bytes(data[4:8], "little") + 8 == len(data))
    cursor, metadata, count = 12, 12, 0
    fmt = None
    audio_size = None
    while cursor < len(data):
        count += 1
        _require(count <= MAX_ELEMENTS and cursor + 8 <= len(data))
        name = data[cursor:cursor + 4]
        length = int.from_bytes(data[cursor + 4:cursor + 8], "little")
        start = cursor + 8
        end = start + length
        cursor = end + (length & 1)
        _require(cursor <= len(data))
        if name == b"data":
            _require(audio_size is None and fmt is not None and length > 0)
            audio_size = length
            metadata += 8
        else:
            metadata += cursor - start + 8
            _require(metadata <= MAX_HEADER_BYTES)
            if name == b"fmt ":
                _require(fmt is None and length >= 16)
                encoding, channels, rate, byte_rate, align, bits = struct.unpack_from("<HHIIHH", data, start)
                if encoding == 0xFFFE:  # WAVE_FORMAT_EXTENSIBLE, PCM or IEEE float
                    _require(length >= 40 and int.from_bytes(data[start + 16:start + 18], "little") >= 22)
                    extension = data[start + 24:start + 40]
                    _require(extension[4:] == bytes.fromhex("00001000800000aa00389b71"))
                    encoding = int.from_bytes(extension[:4], "little")
                    valid_bits = int.from_bytes(data[start + 18:start + 20], "little")
                    _require(0 < valid_bits <= bits)
                _require(encoding in (1, 3) and 1 <= channels <= 32 and 1000 <= rate <= 384000)
                _require(bits in ((32, 64) if encoding == 3 else (8, 16, 24, 32)))
                _require(align == channels * (bits // 8) and byte_rate == rate * align)
                fmt = (byte_rate, align)
    _require(cursor == len(data) and fmt is not None and audio_size is not None)
    byte_rate, align = fmt
    _require(audio_size % align == 0)
    return audio_size / byte_rate


def _ebml_vint(data: bytes, pos: int, end: int, *, identifier: bool = False):
    _require(pos < end)
    first = data[pos]
    _require(first != 0)
    width = 1
    marker = 0x80
    while not first & marker:
        width += 1
        marker >>= 1
    _require(width <= (4 if identifier else 8) and pos + width <= end)
    result = first if identifier else first & (marker - 1)
    for index in range(pos + 1, pos + width):
        result = result << 8 | data[index]
    unknown = not identifier and result == (1 << (7 * width)) - 1
    return result, width, unknown


def _ebml_elements(data: bytes, start: int, end: int, budget: list[int], *, allow_unknown=()):
    pos = start
    while pos < end:
        budget[0] += 1
        _require(budget[0] <= MAX_ELEMENTS)
        identifier, id_width, _ = _ebml_vint(data, pos, end, identifier=True)
        size, size_width, unknown = _ebml_vint(data, pos + id_width, end)
        payload = pos + id_width + size_width
        if unknown:
            _require(identifier in allow_unknown)
        stop = end if unknown else payload + size
        _require(payload <= stop <= end and stop > pos)
        yield identifier, payload, stop
        pos = stop
    _require(pos == end)


def _duration_webm(data: bytes) -> float:
    _require(data[:4] == b"\x1a\x45\xdf\xa3")
    budget = [0]
    seen_header = False
    seen_segment = False
    duration = None
    seen_cluster = False
    scale = 1_000_000  # default Matroska TimecodeScale (nanoseconds)
    for identifier, start, end in _ebml_elements(data, 0, len(data), budget, allow_unknown=(0x18538067,)):
        if identifier == 0x1A45DFA3:
            _require(not seen_header and not seen_segment and end <= MAX_HEADER_BYTES)
            doctypes = []
            for key, first, last in _ebml_elements(data, start, end, budget):
                if key == 0x4282:
                    doctypes.append(data[first:last])
            _require(len(doctypes) == 1 and doctypes[0] in (b"webm", b"matroska"))
            seen_header = True
        elif identifier == 0x18538067:
            _require(seen_header and not seen_segment)
            seen_segment = True
            seen_info = False
            scale_seen = False
            for child, first, last in _ebml_elements(data, start, end, budget, allow_unknown=(0x1F43B675,)):
                if child == 0x1549A966:
                    _require(not seen_info and last <= MAX_HEADER_BYTES)
                    seen_info = True
                    for field, value_start, value_end in _ebml_elements(data, first, last, budget):
                        length = value_end - value_start
                        if field == 0x2AD7B1:
                            _require(not scale_seen and 1 <= length <= 8)
                            scale = int.from_bytes(data[value_start:value_end], "big")
                            _require(0 < scale <= 1_000_000_000)
                            scale_seen = True
                        elif field == 0x4489:
                            _require(duration is None and length in (4, 8))
                            duration = struct.unpack_from(">f" if length == 4 else ">d", data, value_start)[0]
                elif child == 0x1F43B675:
                    _require(last > first)
                    seen_cluster = True
                # Other segment metadata after media (including cues) is skipped, not parsed.
                elif not seen_cluster:
                    _require(last <= MAX_HEADER_BYTES)
        else:
            # The upload is a single EBML document, not concatenated recordings.
            _require(identifier in (0xEC, 0xBF) and not seen_segment and end <= MAX_HEADER_BYTES)
    _require(seen_header and seen_segment and seen_cluster and duration is not None)
    return duration * scale / 1_000_000_000


def _mp4_boxes(data: bytes, start: int, end: int, count: list[int], *, permit_size_zero=False):
    cursor = start
    while cursor < end:
        count[0] += 1
        _require(count[0] <= MAX_ELEMENTS and cursor + 8 <= end)
        size, kind = struct.unpack_from(">I4s", data, cursor)
        header = 8
        if size == 1:
            _require(cursor + 16 <= end)
            size = int.from_bytes(data[cursor + 8:cursor + 16], "big")
            header = 16
        elif size == 0:
            _require(permit_size_zero and kind == b"mdat")
            size = end - cursor
        if kind == b"uuid":
            header += 16
        stop = cursor + size
        _require(size >= header and stop <= end and stop > cursor)
        yield kind, cursor + header, stop, header
        cursor = stop
    _require(cursor == end)


def _duration_mp4(data: bytes) -> float:
    _require(len(data) >= 12 and data[4:8] == b"ftyp")
    count = [0]
    metadata = 0
    duration = None
    seen_ftyp = False
    seen_moov = False
    seen_media = False
    for kind, start, end, header in _mp4_boxes(data, 0, len(data), count, permit_size_zero=True):
        length = end - start
        # Skip the potentially large media payload without scanning it.
        metadata += header if kind == b"mdat" else length + header
        _require(metadata <= MAX_HEADER_BYTES)
        if kind == b"ftyp":
            _require(not seen_ftyp and start == header and length >= 8 and length % 4 == 0)
            seen_ftyp = True
        elif kind == b"mdat":
            _require(length > 0)
            seen_media = True
        elif kind == b"moov":
            _require(not seen_moov)
            seen_moov = True
            for child, first, last, _ in _mp4_boxes(data, start, end, count):
                if child != b"mvhd":
                    continue
                _require(duration is None and last - first >= 4)
                version = data[first]
                if version == 0:
                    _require(last - first >= 20)
                    timescale, ticks = struct.unpack_from(">II", data, first + 12)
                    _require(ticks != 0xFFFFFFFF)
                elif version == 1:
                    _require(last - first >= 32)
                    timescale, ticks = struct.unpack_from(">IQ", data, first + 20)
                    _require(ticks != 0xFFFFFFFFFFFFFFFF)
                else:
                    raise ValueError("Unsupported MP4 movie header")
                _require(timescale > 0)
                duration = ticks / timescale
    _require(seen_ftyp and seen_moov and seen_media and duration is not None)
    return duration


def _duration_ogg(data: bytes) -> float:
    _require(data[:4] == b"OggS")
    cursor = count = 0
    serial = None
    rate = None
    pre_skip = 0
    previous_granule = 0
    previous_sequence = None
    eos = False
    incomplete_packet = False
    while cursor < len(data):
        count += 1
        _require(count <= MAX_ELEMENTS and not eos and cursor + 27 <= len(data))
        _require(data[cursor:cursor + 4] == b"OggS" and data[cursor + 4] == 0)
        flags = data[cursor + 5]
        _require(flags & ~7 == 0 and bool(flags & 1) == incomplete_packet)
        granule, stream_serial, sequence = struct.unpack_from("<QII", data, cursor + 6)
        segments = data[cursor + 26]
        table_start = cursor + 27
        body = table_start + segments
        _require(body <= len(data))
        lacing = data[table_start:body]
        stop = body + sum(lacing)
        _require(stop <= len(data))
        if count == 1:
            _require(bool(flags & 2) and not flags & 1 and sequence == 0 and segments > 0)
            serial = stream_serial
            packet_length = 0
            packet_complete = False
            for length in lacing:
                packet_length += length
                if length < 255:
                    packet_complete = True
                    break
            _require(packet_complete and packet_length <= MAX_HEADER_BYTES and packet_length >= 8)
            header = data[body:body + packet_length]
            if header[:8] == b"OpusHead":
                _require(len(header) >= 19 and 0 < header[8] <= 15 and header[9] > 0)
                rate = 48000  # Opus granule positions are always in 48 kHz samples
                pre_skip = int.from_bytes(header[10:12], "little")
            elif header[:7] == b"\x01vorbis":
                _require(len(header) >= 30 and int.from_bytes(header[7:11], "little") == 0 and header[11] > 0)
                rate = int.from_bytes(header[12:16], "little")
                _require(1000 <= rate <= 384000)
            else:
                raise ValueError("Unsupported Ogg audio codec")
        else:
            _require(stream_serial == serial and not flags & 2 and sequence == (previous_sequence + 1) % (1 << 32))
        previous_sequence = sequence
        incomplete_packet = bool(lacing and lacing[-1] == 255)
        if granule != 0xFFFFFFFFFFFFFFFF:
            _require(previous_granule <= granule < (1 << 63))
            previous_granule = granule
        eos = bool(flags & 4)
        if eos:
            _require(not incomplete_packet and granule != 0xFFFFFFFFFFFFFFFF)
        cursor = stop
    _require(eos and cursor == len(data) and rate is not None and previous_granule > pre_skip)
    return (previous_granule - pre_skip) / rate


def _duration_flac(data: bytes) -> float:
    _require(data[:4] == b"fLaC")
    cursor = count = 4
    samples = rate = None
    last = False
    while not last:
        count += 1
        _require(count <= MAX_ELEMENTS and cursor + 4 <= len(data))
        flags = data[cursor]
        last = bool(flags & 0x80)
        kind = flags & 0x7F
        length = int.from_bytes(data[cursor + 1:cursor + 4], "big")
        start = cursor + 4
        end = start + length
        _require(end <= len(data) and end <= MAX_HEADER_BYTES and kind != 127)
        if kind == 0:
            _require(start == 8 and samples is None and length == 34)
            packed = int.from_bytes(data[start + 10:start + 18], "big")
            rate = (packed >> 44) & 0xFFFFF
            bits = ((packed >> 36) & 0x1F) + 1
            samples = packed & ((1 << 36) - 1)
            _require(1000 <= rate <= 384000 and 4 <= bits <= 32 and samples > 0)
        else:
            _require(samples is not None)
        cursor = end
    _require(samples is not None and rate is not None and cursor + 2 < len(data))
    _require(data[cursor] == 0xFF and data[cursor + 1] & 0xFE == 0xF8)
    return samples / rate


def duration_seconds(data: bytes, mime_type: str) -> float:
    """Return positive container duration, or raise ValueError (fail closed).

    No decoding or filesystem activity. MIME parameters are ignored but the
    selected parser independently checks container magic and internal bounds.
    """
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_AUDIO_BYTES or not isinstance(mime_type, str):
        raise ValueError("Invalid audio data")
    mime = mime_type.split(";", 1)[0].strip().lower()
    kind = _AUDIO_MIME.get(mime)
    if not kind:
        raise ValueError("Unsupported audio MIME type")
    parser = {"wav": _duration_wav, "webm": _duration_webm, "mp4": _duration_mp4,
              "ogg": _duration_ogg, "flac": _duration_flac}[kind]
    try:
        seconds = float(parser(data))
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("Invalid audio duration")
        return seconds
    except (OverflowError, IndexError, struct.error, TypeError) as error:
        raise ValueError("Malformed audio container") from error
