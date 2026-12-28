"""Links to the locked 031 manifests and the 1149 registration."""
from pathlib import Path

from ..codec import fingerprint, hash_file, read_json
from ..orders.budget import ReplayBudget
from ..orders.evidence import unpacked
from ..orders.flight import ORDERS, SCOPES
from ..orders.inputs import Unknown, registration
from ..orders.paired import SIZES
from ..runtime import Pause

STUDY = "1149"
REGISTERED = "043b915c8532e0c5d9567007f7ce06626f52cab4"
DOCUMENTS = {
    "configs/retention.json": "99068d92afb0bc337d849beea7c43256db15acef7f3a28ea27e7e869ac9de6db",
    "docs/retention-protocol.md": "8f6456c4585345725be14670cd0b1cd1099b59671766a2ccde9e33be86873be6",
}
LIMIT = 109_000
SH = tuple(f"SH{i:02}" for i in range(1, 37))
SC = tuple(f"SC{i:02}" for i in range(1, 17))
ARMS = {"SH": ("live", "peer", "clock"), "SC": ("live", "joint")}
FRAMES = tuple(range(0, 40_001, 2000))
FOCUS = ((14, -4, 8), (15, -4, 8))
MECHANISM = (3, 20)
STAGES = ("analyze", "audit", "extension", "fresh", "history", "replay", "uniform")


def require(truth, why):
    if not truth:
        raise Unknown(why)


class Budget(ReplayBudget):
    """Use the serial 031 guard, with the new study's own, smaller allocation."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.folder = self.root / "runs" / STUDY

    def begin(self):
        super().begin()
        if self.new_bytes > LIMIT:
            raise Pause("1149 storage limit reached")

    def reserve(self, amount):
        if type(amount) is not int or amount < 0:
            raise ValueError("invalid storage request")
        if self.new_bytes + amount > LIMIT:
            raise Pause("1149 storage limit reached")
        super().reserve(amount)


def checked(root, name, digest):
    path = root / name
    require(not path.is_symlink() and path.is_file() and hash_file(path) == digest,
            "missing or changed frozen input " + name)
    return path


def read_plan(root):
    for name, digest in DOCUMENTS.items():
        checked(root, name, digest)
    plan = read_json(root / "configs/retention.json")
    previous = registration(root)
    for panel, arms in ARMS.items():
        spec, old = plan["panels"][panel], previous["panels"][panel]
        require(spec["enrollment"] == old["run"] and spec["n"] == old["n"]
                and spec["size"] == old["size"] and tuple(spec["arms"]) == arms
                and set(arms) <= set(old["arms"]), "changed enrollment")
    require(plan["number"] == STUDY and tuple(plan["steps"]) == FRAMES
            and tuple(plan["orders"]) == ORDERS and tuple(plan["scopes"]) == SCOPES
            and tuple(plan["panels"]["SH"]["buckets"]) == tuple(SIZES)
            and tuple(map(tuple, plan["panels"]["SC"]["focus"])) == FOCUS
            and plan["resources"]["current_limit"] == LIMIT,
            "registration and implementation disagree")
    return plan


class Archive:
    """Validate input identities before opening individual, compressed split receipts."""

    def __init__(self, timer):
        self.timer, self.root = timer, timer.root
        self.plan = read_plan(self.root)
        for name, digest in self.plan["inputs"].items():
            timer.check()
            checked(self.root, name, digest)
        manifest = read_json(self.root / "versions/031/manifest.json")
        self.records = manifest["records"]
        self.outputs = manifest["outputs"]
        self.seals = {}
        index = read_json(self.root / "report/orders_index.json")
        for stage in STAGES:
            timer.check()
            key = f"runs/1148/{stage}"
            info = read_json(self.root / key / "index.json")
            spec = read_json(checked(self.root, key + "/manifest.json",
                                     self.records[key + "/manifest.json"]))
            require(fingerprint(spec) == info["binding"]
                    and info["science"] == index["seals"][stage]
                    and info["parts"] == len(spec["keys"]), "incorrect 031 receipt index")
            self.seals[stage] = info["binding"]
        for name in ("orders_effects.csv", "orders_splits.csv", "orders_curves.csv",
                     "orders_history.csv", "orders.json"):
            timer.check()
            self.output(name)
        self.previous_core = {k: sha for k, sha in manifest["sources"].items()
                              if k.startswith("autocurriculum/") and k.endswith(".py")}

    def audit_code(self):
        """Check the actual implementations, without relying on a Git installation."""
        for j, (name, digest) in enumerate(self.previous_core.items()):
            if j % 16 == 0:
                self.timer.check()
            checked(self.root, name, digest)
        return fingerprint(self.previous_core)

    def output(self, name):
        key = "report/" + name
        return checked(self.root, key, self.outputs[key])

    def read(self, stage, split):
        self.timer.check()
        name = f"runs/1148/{stage}/{split}.bin"
        value, _ = unpacked(checked(self.root, name, self.records[name]), self.seals[stage], split)
        return value


def binding(archive, modules):
    directory = Path(__file__).parent
    return {"study": STUDY, "registration": REGISTERED, "documents": DOCUMENTS,
            "source_version": "031", "inputs": fingerprint(archive.plan["inputs"]),
            "original_code": archive.audit_code(),
            "implementation": {key: hash_file(directory / (key + ".py")) for key in modules}}
