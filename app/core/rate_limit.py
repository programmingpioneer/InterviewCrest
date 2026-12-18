"""Bounded single-process limiter for local development only."""
from collections import OrderedDict
from threading import Lock
from time import monotonic

class LocalRateLimiter:
    def __init__(self, max_keys=10000, clock=monotonic):
        if max_keys<1:
            raise ValueError("Invalid capacity")
        self.max_keys=max_keys
        self.clock=clock
        self.entries=OrderedDict()
        self.lock=Lock()

    def allow(self,key,limit,window):
        if limit<1 or window<=0:
            raise ValueError("Invalid rate policy")
        with self.lock:
            now=self.clock()
            # Each key has a fixed policy for its lifetime.
            entry=self.entries.get(key)
            if entry and entry[0]<=now:
                del self.entries[key]
                entry=None
            if entry is None:
                if len(self.entries)>=self.max_keys:
                    for k,(expiry,_) in list(self.entries.items()):
                        if expiry<=now:
                            del self.entries[k]
                    if len(self.entries)>=self.max_keys:
                        return False
                self.entries[key]=(now+window,1)
                return True
            expiry,count=entry
            if count>=limit:
                return False
            self.entries[key]=(expiry,count+1)
            return True
