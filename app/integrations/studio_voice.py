"""Explicit local Windows studio voice provider.

It produces plain-text speech and timed mouth positions. No model download,
external service, recorded candidate audio or persistent audio cache.
"""
import base64
import io
import json
import os
from pathlib import Path
import subprocess
from threading import BoundedSemaphore
import wave

VOICES = {
    "studio:alex": {"id":"studio:alex","name":"David","gender":"Male","avatar":"alex"},
    "studio:maya": {"id":"studio:maya","name":"Zira","gender":"Female","avatar":"maya"},
}
RATES = {"0.85","1","1.15","1.25"}
GREETING = "Welcome to your interview. Can you hear me clearly?"
CLOSING = "Thanks for your time. Let's review your interview."

class VoiceUnavailable(Exception):
    pass

class WindowsStudioVoice:
    def __init__(self):
        if os.name != "nt":
            raise VoiceUnavailable("Windows speech is unavailable")
        self.exe = Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32/WindowsPowerShell/v1.0/powershell.exe"
        self.script = Path(__file__).with_name("studio_speech.ps1")
        self.semaphore = BoundedSemaphore(2)
        installed = self._run({"action":"catalog"})
        self.available = tuple(k for k in VOICES if k in installed)
        if not self.available:
            raise VoiceUnavailable("No studio voices installed")

    def _run(self, data):
        try:
            result = subprocess.run(
                [str(self.exe),"-NoLogo","-NoProfile","-NonInteractive","-File",str(self.script)],
                input=json.dumps(data,ensure_ascii=True).encode("ascii"),
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                timeout=10,check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            return json.loads(result.stdout.decode("utf-8-sig"))
        except (OSError,subprocess.SubprocessError,UnicodeError,ValueError) as exc:
            # Do not expose subprocess details or prompt contents to clients.
            raise VoiceUnavailable("Studio voice not available") from exc

    def catalog(self):
        return [dict(VOICES[k]) for k in self.available]

    def synthesize(self, voice, rate, text):
        if voice not in self.available or rate not in RATES or not isinstance(text,str) or not 1<=len(text)<=500:
            raise VoiceUnavailable("Invalid studio voice request")
        if not self.semaphore.acquire(blocking=False):
            raise VoiceUnavailable("Studio voices busy")
        try:
            raw=self._run({"action":"speak","voice":voice,"rate":rate,"text":text})
            audio=base64.b64decode(raw["audio"],validate=True)
            if not 44<len(audio)<=2_800_000:
                raise ValueError("Invalid audio size")
            with wave.open(io.BytesIO(audio)) as w:
                duration=round(w.getnframes()*1000/w.getframerate())
                if w.getnchannels()!=1 or w.getsampwidth()!=2 or not 100<=duration<=90000:
                    raise ValueError("Invalid audio")
            # Speech events are positions in the generated waveform. Reject malformed cues.
            cues=[]
            for cue in raw["cues"]:
                if not isinstance(cue,list) or len(cue)!=3 or any(type(v) is not int for v in cue):
                    raise ValueError("Invalid cue")
                start,viseme,span=cue
                if 0<=start<=duration and 0<=viseme<=21 and 0<=span<=5000:
                    cues.append([start,viseme,min(span,duration-start)])
            if not cues:
                raise ValueError("Missing speech timing")
            cues.sort(key=lambda row:row[0])
            return {"audio":raw["audio"],"cues":cues,"duration_ms":duration,"voice":voice}
        except (KeyError,TypeError,ValueError,wave.Error) as exc:
            raise VoiceUnavailable("Invalid generated audio") from exc
        finally:
            self.semaphore.release()
