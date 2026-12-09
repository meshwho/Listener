"""Bounded audio FIFO with preserved control commands."""
from collections import deque
from dataclasses import dataclass
from queue import Empty
from threading import Condition

SPLIT = object()
STOP = object()


@dataclass(frozen=True)
class AudioBlock:
    data: bytes
    duration: float
    sequence: int


class AudioQueue:
    def __init__(self, max_seconds=30.0, max_blocks=300):
        if max_seconds <= 0 or max_blocks < 1:
            raise ValueError("Audio queue limits must be positive")
        self.max_seconds = max_seconds
        self.max_blocks = max_blocks
        self._items = deque()
        self._condition = Condition()
        self._seconds = 0.0
        self._blocks = 0
        self._dropped = 0.0
        self._sequence = 0

    def put_audio(self, data, duration):
        if not data or duration <= 0:
            return
        with self._condition:
            if self._items and self._items[-1] is STOP:
                return
            block = AudioBlock(data, duration, self._sequence)
            self._sequence += 1
            self._items.append(block)
            self._seconds += duration
            self._blocks += 1
            while (self._blocks > self.max_blocks
                   or self._seconds > self.max_seconds + 1e-9):
                for index, item in enumerate(self._items):
                    if isinstance(item, AudioBlock):
                        del self._items[index]
                        self._blocks -= 1
                        self._seconds = max(0.0, self._seconds - item.duration)
                        self._dropped += item.duration
                        # Adjacent splits have the same effect as one split.
                        if (0 < index < len(self._items)
                                and self._items[index - 1] is SPLIT
                                and self._items[index] is SPLIT):
                            del self._items[index]
                        break
            if self._blocks == 0:
                self._seconds = 0.0
            self._condition.notify()

    def put_control(self, command):
        if command is not SPLIT and command is not STOP:
            raise ValueError("Unknown audio command")
        with self._condition:
            if self._items and self._items[-1] is STOP:
                return
            if command is SPLIT and self._items and self._items[-1] is SPLIT:
                return
            self._items.append(command)
            self._condition.notify()

    def get(self, timeout=None):
        with self._condition:
            if not self._condition.wait_for(lambda: bool(self._items), timeout):
                raise Empty
            item = self._items.popleft()
            if isinstance(item, AudioBlock):
                self._blocks -= 1
                self._seconds = max(0.0, self._seconds - item.duration)
                if self._blocks == 0:
                    self._seconds = 0.0
            return item

    def stats(self):
        with self._condition:
            return self._seconds, self._dropped

    def clear_pending(self):
        with self._condition:
            self._items.clear()
            self._blocks = 0
            self._seconds = 0.0


def adaptive_preview_interval(base, pending_seconds):
    if pending_seconds >= 2.0 - 1e-9:
        return None
    if pending_seconds > 0.5 + 1e-9:
        return base * 4
    if pending_seconds > 0.3 + 1e-9:
        return base * 2
    return base
