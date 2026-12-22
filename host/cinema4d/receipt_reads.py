"""Bounded Windows sharing retries for already published native receipts.

Only file reads are repeated. Never resubmit a native request, republish a
frame, alter permissions or change receipt validation after an I/O error.
"""
import errno
import os
import time

WINDOWS=os.name=="nt"

class ReceiptRead:
    def __init__(self,grace=2.0,*,clock=None):
        self.grace=grace;self.clock=clock or time.monotonic;self.denied_since=None

    def attempt(self,read):
        try:
            value=read()
        except PermissionError as exc:
            code=getattr(exc,"winerror",None)
            # Python's Windows CRT can expose sharing violations as EACCES
            # without winerror. Give that ambiguous case the same short grace
            # period, but never retry explicit ERROR_ACCESS_DENIED (5).
            if not WINDOWS or (code not in (32,33) and not (code is None and exc.errno==errno.EACCES)):
                raise
            now=self.clock()
            if self.denied_since is None:self.denied_since=now
            if now-self.denied_since>=self.grace:raise
            return None
        self.denied_since=None
        return value
