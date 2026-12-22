"""Event ABI for the isolated experiment. Nothing here is an Olympus API."""

from dataclasses import astuple, dataclass, fields, replace
from enum import IntEnum
from struct import Struct

UINT_MAX = 0xFFFFFFFF
INFINITY = UINT_MAX


class Op(IntEnum):
    ATTACH = 1
    SWITCH = 2
    LOST = 3
    DISABLE = 4
    START = 5
    RETRY = 6
    ACK = 7
    STOP = 8
    QUERY = 9
    COPY = 10
    ENQUEUE = 11
    CALLBACK = 12
    EXPIRE = 13
    SLOT = 14
    TICK = 15
    MOVEMENT = 16
    MODE_DIAL = 17
    BANK = 18
    MYSET = 19
    MOVIE = 20
    PLAYBACK = 21
    SLEEP = 22
    PHOTO = 23
    AFL_ON = 24
    FOCUS_CLEAR = 25


# Synthetic body-wide notifications, separate from the stock event numbers.
MODE_INDICATIONS = (Op.MODE_DIAL, Op.BANK, Op.MYSET, Op.MOVIE, Op.PLAYBACK, Op.SLEEP)
WITHDRAWALS = (*MODE_INDICATIONS, Op.LOST, Op.ATTACH, Op.AFL_ON)


class Status(IntEnum):
    OFF = 0
    PENDING = 1
    READY = 2
    UNAVAILABLE = 3
    TRANSFER_ERROR = 4
    TIMEOUT = 5
    OUT_OF_TOLERANCE = 6


def words(record):
    return Struct("<" + "I" * len(fields(record)))


@dataclass(frozen=True)
class Event:
    op: Op
    seq: int
    now: int
    session: int = 0
    attempt: int = 0
    query: int = 0
    value: int = 0
    mm: int = 0
    calibration_session: int = 0
    calibration_mm: int = 0
    target: int = 0
    tolerance: int = 0
    deadline: int = 0
    copied: int = 0
    upper_count: int = 0
    pulse: int = 0
    reply_pulse: int = 0
    echo: int = 0

    def pack(self):
        values = astuple(self)
        notice = self.op in WITHDRAWALS or (self.op is Op.SWITCH and self.value == 2)
        if (type(self.op) is not Op or (self.seq == 0 and not notice) or
                any(type(v) is not int or not 0 <= v <= UINT_MAX for v in values[1:])):
            raise ValueError("Expected a known operation, nonzero sequence and unsigned words")
        return EVENT_WORDS.pack(*values)

    def reviewed(self, last_seq):
        """In a synthetic stream, number the rejection of a missing callback ID.

        The assigned number orders only the adapter's error report. It must
        never turn a missing source sequence into successful evidence.
        """
        if self.op is Op.CALLBACK and self.seq is None:
            if last_seq == UINT_MAX:
                raise ValueError("Synthetic sequence exhausted")
            return replace(self, seq=last_seq + 1, value=1)
        return self

    def withdrawal(self):
        """Reserve sequence zero for revocation alone, never for positive evidence."""
        if type(self.seq) is not int or not 0 < self.seq <= UINT_MAX:
            if self.op is Op.SWITCH:
                return replace(self, seq=0, value=2)
            if self.op in WITHDRAWALS:
                return replace(self, seq=0)
        return self

    def pack_for_controller(self):
        """Deliver withdrawals even when their source fields cannot fit an ABI word."""
        if self.op is Op.START and (type(self.tolerance) is not int
                                    or not 0 <= self.tolerance <= UINT_MAX):
            # The first out-of-range pulse count forces rejection without truncating
            # to a valid value or dropping the request that cancels a previous Ready.
            return replace(self, tolerance=65536).pack()
        return self.withdrawal().pack()


@dataclass(frozen=True)
class State:
    status: int = Status.OFF
    last_seq: int = 0
    session: int = 0
    clear: int = 0
    attempt: int = 0
    retries: int = 0
    field: int = 0
    target: int = 0
    tolerance: int = 0
    deadline: int = 0
    now: int = 0
    success: int = 0
    stop: int = 0
    query: int = 0
    copy_ok: int = 0
    pulse: int = 0
    queued: int = 0
    finished: int = 0
    callback: int = 0
    switch_seq: int = 0
    clear_at_selection: int = 0
    mode_pending: int = 0
    focus_pending: int = 0

    @property
    def name(self):
        return Status(self.status).name.lower()

    def pack(self):
        return STATE_WORDS.pack(*astuple(self))


EVENT_WORDS = words(Event)
STATE_WORDS = words(State)
