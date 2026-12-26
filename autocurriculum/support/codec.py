"""Lossless storage for a batch of greedy action sets.

The 021 format already separates ordered state keys and changes to action
masks. Store those same events using a small adaptive range ANS model.
Model counts restart for each file. This code never participates in action
selection. No previous file, score, corpus or probability table is needed.
"""
from base64 import b64decode, b64encode
from bisect import bisect_right
import zlib

BITS = 15
SIZE = 1 << BITS
LOW = 1 << 23
MAX_ROWS = 40 * 64 * 6


class Model:
    """Cumulative integer weights with a half-count prior for each symbol."""
    def __init__(self):
        self.counts = {}

    def distribution(self, key, size):
        values = self.counts.get(key)
        if values is None:
            values = self.counts[key] = list(range(size+1))
        return values

    @staticmethod
    def update(values, symbol):
        total = values[-1]
        start = (values[symbol] << BITS) // total
        stop = (values[symbol+1] << BITS) // total
        for i in range(symbol+1, len(values)):
            values[i] += 2
        if values[-1] >= SIZE-1:
            running = last = 0
            for i in range(1, len(values)):
                running += (values[i]-last+1)//2
                last, values[i] = values[i], running
        return start, stop-start


class Encoder(Model):
    def __init__(self):
        super().__init__()
        self.events = []

    def emit(self, key, size, symbol):
        if not 0 <= symbol < size:
            raise ValueError("symbol outside the alphabet")
        counts = self.distribution(key, size)
        self.events.append(self.update(counts, symbol))

    def literal(self, value):
        if not 0 <= value < 256:
            raise ValueError("literal outside the alphabet")
        self.events.append((value << (BITS-8), SIZE >> 8))

    def finish(self):
        state = LOW
        data = bytearray()
        for start, width in reversed(self.events):
            limit = ((LOW >> BITS) << 8)*width
            while state >= limit:
                data.append(state & 255)
                state >>= 8
            q, r = divmod(state, width)
            state = (q << BITS) + start + r
        return state.to_bytes(4, "big") + data[::-1]


class Decoder(Model):
    def __init__(self, data):
        super().__init__()
        self.state = int.from_bytes(data[:4], "big")
        self.data = data
        self.position = 4
        if len(data) < 4 or not LOW <= self.state < LOW << 8:
            raise ValueError("invalid initial state")

    def advance(self, start, width):
        self.state = width*(self.state >> BITS) + (self.state & (SIZE-1)) - start
        while self.state < LOW:
            if self.position == len(self.data):
                raise ValueError("truncated action stream")
            self.state = (self.state << 8) + self.data[self.position]
            self.position += 1

    def take(self, key, size):
        counts = self.distribution(key, size)
        point = (((self.state & (SIZE-1))+1)*counts[-1] - 1) >> BITS
        symbol = bisect_right(counts, point)-1
        self.advance(*self.update(counts, symbol))
        return symbol

    def literal(self):
        value = (self.state & (SIZE-1)) >> (BITS-8)
        self.advance(value << (BITS-8), SIZE >> 8)
        return value

    def finish(self):
        if self.state != LOW or self.position != len(self.data):
            raise ValueError("unconsumed action data")


def context(key):
    velocity = ((key >> 3) & 63)-32
    return (key & 7) + 6*(int(velocity >= -4)+int(velocity > 0))


def legal(key, mask):
    group = key & 7
    return 1 <= key >> 9 <= 40 and group <= 5 and 0 < mask < (1 << min(group+1, 3))


def encode_one(writer, raw):
    key = pos = 0
    while pos < len(raw):
        gap = 0
        while pos < len(raw) and raw[pos] == 255:
            gap += 255
            pos += 1
        if pos == len(raw):
            raise ValueError("truncated row")
        gap += raw[pos]
        pos += 1
        if not gap:
            raise ValueError("duplicate row")
        writer.emit(("key", key & 7), 17, min(gap, 16))
        if gap >= 16:
            writer.literal(gap >> 8)
            writer.literal(gap & 255)
        key += gap
        region = context(key)
        previous = step = 0
        while True:
            if pos == len(raw):
                raise ValueError("truncated sequence")
            delta, mask = divmod(raw[pos], 8)
            pos += 1
            writer.emit(("time", region, previous), 21, delta)
            if delta == 0:
                if mask or not step:
                    raise ValueError("empty action change")
                break
            step += delta
            if step > 20 or not legal(key, mask) or previous == mask:
                raise ValueError("invalid policy change")
            writer.emit(("mask", region, previous, delta == 1), 7, mask-1)
            previous = mask
    writer.emit(("key", key & 7), 17, 0)


def decode_one(reader):
    block = bytearray()
    key = 0
    for _ in range(MAX_ROWS+1):
        gap = reader.take(("key", key & 7), 17)
        if gap == 0:
            return bytes(block)
        if gap == 16:
            gap = (reader.literal() << 8) + reader.literal()
            if gap < 16:
                raise ValueError("noncanonical state gap")
        key += gap
        jumps, rest = divmod(gap, 255)
        block.extend(b"\xff"*jumps)
        block.append(rest)
        region = context(key)
        previous = step = 0
        while True:
            delta = reader.take(("time", region, previous), 21)
            if delta == 0:
                if not step:
                    raise ValueError("decoded empty action sequence")
                block.append(0)
                break
            step += delta
            mask = 1+reader.take(("mask", region, previous, delta == 1), 7)
            if step > 20 or not legal(key, mask) or mask == previous:
                raise ValueError("invalid decoded policy")
            block.append(8*delta+mask)
            previous = mask
    raise ValueError("too many policy rows")


def combine(policies):
    writer = Encoder()
    for value in policies:
        encode_one(writer, zlib.decompress(b64decode(value, validate=True)))
    return b64encode(writer.finish()).decode("ascii")


def separate(stream, count):
    reader = Decoder(b64decode(stream, validate=True))
    policies = [b64encode(zlib.compress(decode_one(reader), 9)).decode("ascii")
                for _ in range(count)]
    reader.finish()
    return policies
