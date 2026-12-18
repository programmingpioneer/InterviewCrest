"""Test-only mail adapter. Never logs verification codes."""
from dataclasses import dataclass, field

@dataclass
class TestMailer:
    messages: list[tuple[str,str]] = field(default_factory=list, repr=False)
    def send_verification(self, email: str, code: str):
        self.messages.append((email,code))

    resets: list[tuple[str,str]] = field(default_factory=list, repr=False)
    def send_reset(self, email: str, token: str):
        self.resets.append((email,token))
