"""Independent reader for 030. No imports from the original decoder or simulator."""
from base64 import b64decode
from functools import lru_cache
from hashlib import sha256
from itertools import accumulate

from autocurriculum.codec import fingerprint, hash_file, read_json


def ensure(test, what):
    if not test:
        raise ValueError("reference check failed: " + what)


class Symbols:
    """Decode rANS using individual frequencies and a linear interval search."""
    def __init__(self, blob):
        self.data = b64decode(blob, validate=True)
        self.value = int.from_bytes(self.data[:4], "big")
        ensure(2**23 <= self.value < 2**31, "range state")
        self.cursor = 4
        self.freq = {}

    def shrink(self, lo, hi):
        high, slot = divmod(self.value, 32768)
        ensure(lo <= slot < hi, "invalid interval")
        self.value = high * (hi-lo) + (slot-lo)
        while self.value < 8388608:
            ensure(self.cursor < len(self.data), "truncated byte")
            self.value = self.value * 256 + self.data[self.cursor]
            self.cursor += 1

    def octet(self):
        cell = (self.value % 32768) // 128
        self.shrink(128*cell, 128*(cell+1))
        return cell

    def symbol(self, key, count):
        if key not in self.freq:
            self.freq[key] = [1] * count
        freq = self.freq[key]
        size = sum(freq)
        slot = self.value % 32768
        lo = 0
        for idx, end in enumerate(accumulate(freq)):
            hi = end * 32768 // size
            if slot < hi:
                self.shrink(lo, hi)
                freq[idx] += 2
                if size + 2 >= 32767:
                    self.freq[key] = [(x + 1) // 2 for x in freq]
                return idx
            lo = hi
        raise ValueError("invalid rANS symbol")

    def student(self):
        """Directly fill a 21-byte history for each integer row address."""
        rows = {}
        address = 0
        while True:
            gap = self.symbol((0, address % 8), 17)
            if not gap:
                return rows
            if gap == 16:
                gap = self.octet() * 256 + self.octet()
                ensure(gap >= 16, "gap encoding")
            address += gap
            h, rest = divmod(address, 512)
            v, g = divmod(rest, 8)
            v -= 32
            ensure(1 <= h <= 40 and g <= 5, "row key")
            region = g + (0 if v < -4 else 6 if v <= 0 else 12)
            tick = last = 0
            history = bytearray(21)
            while True:
                after = self.symbol((1, region, last), 21)
                if after == 0:
                    ensure(tick > 0, "empty row")
                    break
                tick += after
                mask = self.symbol((2, region, last, after == 1), 7) + 1
                ensure(tick <= 20 and mask != last and mask.bit_length() <= min(3, g + 1),
                       "row mask or checkpoint")
                history[tick:] = bytes([mask]) * (21-tick)
                last = mask
            rows[address] = bytes(history)

    def done(self):
        ensure(self.cursor == len(self.data) and self.value == 8388608, "leftover action bits")


def frame_proof(rows):
    """Same byte specification as the audit, evaluated in row-major order."""
    frames = [bytearray() for _ in range(21)]
    for address, history in rows.items():
        prefix = bytes((address // 512, (address // 8 % 64 - 32) % 256, address % 8))
        for tick, m in enumerate(history):
            if m:
                frames[tick].extend(prefix)
                frames[tick].append(m)
    digest = sha256()
    for data in frames:
        digest.update((len(data)//4).to_bytes(4, "big"))
        digest.update(data)
    return sum(map(len, frames))//4, digest.hexdigest()


def map_function(spec):
    """Compile actual reserve to row group independently of the learner and scorer."""
    mode = spec["kind"]
    ensure(mode in ("energy", "empirical", "neighbor"), "unknown fuel grouping")
    if mode == "energy":
        ensure(spec == dict(kind=mode, height=4, speed=2, bias=1, offset=2,
                            minimum=4, low=4), "different energy law")
    cuts = {(h, v): t for h, v, t in spec.get("cuts", [])}
    links = {(h, v, f): g for h, v, f, g in spec.get("links", [])}
    ensure(len(cuts) == len(spec.get("cuts", [])) and len(links) == len(spec.get("links", [])),
           "duplicate locations")

    def key(h, v, f):
        ensure(0 < h <= 40 and -32 <= v <= 31 and 0 <= f <= 24, "out of domain")
        if (h, v, f) in links:
            group = links[h, v, f]
        elif f < 4:
            group = f
        elif (h, v) in cuts:
            group = 5 if f >= cuts[h, v] else 4
        else:
            group = 5 if (f+2)**2 > 4*h + 2*v*v else 4
        ensure(0 <= group <= 5 and min(group, 2) == min(f, 2), "unaffordable group")
        return 512*h + 8*(v+32) + group

    return key


def actions(scope, order):
    """Compute all legal first choices by sorting explicit action lists."""
    ensure(scope in ("both", "empty", "tie") and sorted(order) == list("012"), "order")
    rank = tuple(map(int, order))
    out = []
    for f in range(3):
        row = []
        for mask in range(2**(f+1)):
            candidates = [a for a in range(f+1) if (not mask) or mask & (1 << a)]
            change = scope == "both" or scope == ("tie" if mask else "empty")
            row.append(min(candidates, key=rank.index) if change else min(candidates))
        out.append(row)
    return out


def play(origin, rows, key, frame, choices, *, override=None):
    """No prefix reuse or old trajectories. Recompute even wholly strict flights."""
    h, v, fuel = origin
    masks, moves = bytearray(), bytearray()
    for t in range(24):
        address = key(h, v, fuel)
        mask = rows[address][frame] if address in rows else 0
        table = choices[min(2, fuel)]
        ensure(0 <= mask < len(table), "unaffordable action")
        if override and t + 1 == override[0]:
            move = override[1]
            ensure(move <= fuel and (mask == 0 or mask >> move & 1), "invalid override")
        else:
            move = table[mask]
        masks.append(mask)
        moves.append(move)
        fuel -= move
        h, v = h + v + move - 1, v - 1 + move
        if h < 1:
            end = "soft" if v >= -1 else "crash"
            break
        if h > 40:
            end = "escape"
            break
    else:
        end = "timeout"
    return bytes(masks), bytes(moves), (max(0, h), v, fuel), end


@lru_cache(maxsize=200000)
def possible(h, v, f, left):
    """Full-state feasibility with actual fuel. Never used by the flight loop."""
    if h <= 0:
        return v >= -1
    if h > 40 or left == 0:
        return False
    for a in range(min(2, f)+1):
        if possible(h+v-1+a, v-1+a, f-a, left-1):
            return True
    return False


def loss(origin, moves, end):
    if end == "soft":
        return None
    h, v, f = origin
    ensure(possible(h, v, f, 24), "invalid original launch")
    for j, a in enumerate(moves, 1):
        h, v, f = h+v-1+a, v-1+a, f-a
        if not possible(h, v, f, 24-j):
            return j
    raise ValueError("no irreversible action")


def checked(path, sha):
    ensure(hash_file(path) == sha, path.name)
    return read_json(path)


def signed(data):
    ensure(fingerprint({k: x for k, x in data.items() if k != "digest"}) == data["digest"],
           "signed data")
    return data


class Archive:
    """Read original commits and their exact enrollment and observation indices."""
    def __init__(self, root, panel):
        self.root = root
        spec = read_json(root/"configs/orders.json")
        record = spec["panels"][panel]
        self.folder = root/"runs"/record["run"]
        self.cfg = checked(self.folder/"config.json", record["config"])
        self.lock = signed(checked(self.folder/"lock.json", record["lock"]))
        self.manifest = checked(self.folder/"manifest.json", record["manifest"])
        self.index = signed(checked(self.folder/"scores.json", record["scores"]))
        self.assign = checked(root/"runs/1100/manifest.json", spec["enrollment"])["splits"]
        self.keys = {name: map_function(arm["fuel"]) for name, arm in self.cfg["arms"].items()}
        ensure(self.lock["manifest"] == record["manifest"] and self.manifest["config"] == record["config"]
               and self.index["locks"] == {p["run"]: p["lock"] for p in spec["panels"].values()},
               "original lock chain")
        ensure(set(self.lock["files"]) == set(self.index["files"]) == set(self.manifest["jobs"]),
               "pair lists")

    def starts(self, name):
        info = self.assign[name]
        ensure(self.cfg["splits"][name] == info["seeds"], "changed seeds")
        return checked(self.root/"runs/1100"/name/"sealed.json.gz", info["archives"]["sealed"])

    def pair(self, split, pair_number):
        seeds = self.cfg["splits"][split][2*pair_number:2*pair_number+2]
        ensure(len(seeds) == 2, "incomplete pair")
        job = f"{split}-{seeds[0]}-{seeds[1]}"
        receipt = checked(self.folder/"receipts"/(job+".json"), self.lock["files"][job])
        raw = checked(self.folder/"batches"/(job+".json.gz"), receipt["hash"])
        saved = signed(checked(self.folder/"sealed"/(job+".json.gz"), self.index["files"][job]))
        ensure(raw["key"] == job == receipt["key"] == saved["key"]
               and raw["identity"] == receipt["identity"] == self.manifest["identity"]
               and saved["locks"] == self.index["locks"], "wrong records")
        ordered = [(arm, s) for arm in self.cfg["order"] for s in seeds]
        ensure(len(raw["rows"]) == len(ordered) and receipt["steps"] == 40000 * len(ordered)
               and not receipt["extra_steps"], "enrollment or cost")
        reader = Symbols(raw["stream"])
        for (arm, seed), observation in zip(ordered, saved["results"], strict=True):
            yield arm, seed, reader.student(), observation
        reader.done()
