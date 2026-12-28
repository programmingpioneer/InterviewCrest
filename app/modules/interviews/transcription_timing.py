"""Timing contract for a future trusted hosted transcription producer.

This module does not record, upload, transcribe or enable hosted audio.
Only server-persisted pending transcripts can use this timing path.
"""
import os
from datetime import timedelta
from fastapi import HTTPException


def transcription_grace():
    value = os.environ.get("IC_VOICE_TRANSCRIBE_GRACE_SECONDS", "15")
    try:
        seconds = int(value)
    except ValueError:
        return 15
    return seconds if 1 <= seconds <= 60 else 15


def pending_answer(state, identifier, index, now, parse_time):
    """Validate complete and current server-originated transcript before save."""
    pending = state.get("pending_transcript")
    if (not isinstance(pending, dict) or pending.get("id") != identifier
            or pending.get("index") != index):
        raise HTTPException(409, "Transcript unavailable. Retry transcription.")
    if not state.get("voice", {}).get("consent", {}).get("granted"):
        raise HTTPException(403, "Voice consent withdrawn. Retry after giving consent.")
    stopped = parse_time(pending.get("recording_stopped_at"))
    created = parse_time(pending.get("created_at"))
    expires = parse_time(pending.get("expires_at"))
    started = parse_time(state.get("turn_started_at"))
    deadline = parse_time(state.get("turn_deadline"))
    text = pending.get("text")
    if (not stopped or not created or not expires or not started or not deadline
            or not started <= stopped <= deadline + timedelta(seconds=5)
            or not stopped <= created <= now < expires
            or not isinstance(text, str) or not 1 <= len(text.strip()) <= 4000):
        raise HTTPException(409, "Transcript unavailable or recording expired. Retry transcription.")
    if created > stopped + timedelta(seconds=transcription_grace()):
        raise HTTPException(409, "Transcription took too long. Retry transcription.")
    if now > created + timedelta(seconds=5):
        raise HTTPException(409, "Answer submission expired. Retry transcription.")
    return pending
