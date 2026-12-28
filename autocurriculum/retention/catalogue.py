"""Make the page portable using a lossless subset of the signed 031 catalogue."""
import json

from ..codec import fingerprint, hash_bytes, read_json
from ..orders.inputs import Panel
from ..orders.replay import locations
from ..support.codec import combine, separate
from .protocol import ARMS, SC, SH, require


def block(page, name):
    marker = f'<script type="application/json" id="{name}">'.encode("ascii")
    require(page.count(marker) == 1, "missing or duplicate data block " + name)
    start = page.index(marker)+len(marker)
    return page[start:page.index(b"</script>", start)]


def reduce_packet(packet, original, keep):
    """Keep both students of each requested arm. Validate the complete old stream."""
    payload = packet["data"]
    require(hash_bytes(payload.encode("ascii")) == packet["sha"], "invalid 031 dyad hash")
    require(keep and len(set(keep)) == len(keep) and len(set(original)) == len(original)
            and set(keep) <= set(original),
            "unknown or repeated arm")
    all_members = separate(payload, len(original)*2)
    selected = [all_members[2*original.index(a)+j] for a in keep for j in (0, 1)]
    packed = combine(selected)
    require(separate(packed, len(selected)) == selected, "lossy page projection")
    return dict(data=packed, sha=hash_bytes(packed.encode("ascii")))


def projection(archive):
    """Read the archived, byte-checked policy data. Never train or infer missing rows."""
    timer = archive.timer
    with timer.batch():
        old = read_json(archive.output("orders.json"))["catalogue"]
        original = json.loads(block(archive.output("orders.html").read_bytes(), "catalogue"))
        require(fingerprint(original) == old["digest"]
                and set(original["partitions"]) == set(SH + SC), "031 projection identity")
        result = dict(fuel=original["fuel"], partitions={})
    for panel, keys in (("SH", SH), ("SC", SC)):
        with timer.batch():
            source = Panel(timer, panel)
            keep = ARMS[panel]
            for arm in keep:
                fuel = result["fuel"]["joint" if arm == "joint" else "live"]
                require(fuel == source.ctx.cfg["arms"][arm]["fuel"], "wrong browser fuel map")
        for name in keys:
            with timer.batch():
                view = original["partitions"][name]
                order = [a for a in source.methods if a in source.arms]
                seeds = source.splits[name]
                starts = [[b+1, i, *s] for b, i, s in locations(source.starts(name), panel == "SC")]
                require(view["arms"] == order and view["seeds"] == seeds and view["starts"] == starts
                        and len(view["packets"])*2 == len(seeds), "incorrect browser assignment")
                packets = []
            for packet in view["packets"]:
                with timer.batch():
                    packets.append(reduce_packet(packet, order, keep))
            result["partitions"][name] = dict(arms=list(keep), seeds=seeds, starts=starts,
                                                packets=packets)
            if name in ("SH01", "SH12", "SH24", "SH36", "SC16"):
                print("Viewer verified through", name, flush=True)
    return result
