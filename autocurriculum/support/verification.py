"""Write-once, restartable diagnostics on a fixed subset of enrolled training pairs."""
import gzip

from ..adapt.resources import RAW_LIMIT, tree_size
from ..codec import canonical, hash_file, read_json
from ..feedback.files import store
from ..precision.run import groups, label
from ..runtime import Pause, checkpoint
from .workflow import envelope, load


def collect(timer, ctx, lock, folder, manifest, *, resume, check, limit, results, command, produce, validate):
    base = folder/"parts"
    page = folder/"summary.json"
    sealed = page.is_file()
    if base.is_dir() and not (resume or check):
        raise ValueError("continue with --resume")
    if not sealed and check:
        raise ValueError("no completed training diagnostic")
    room = manifest["plan"]["bytes"]-tree_size(folder, timer.check)
    if room < 0:
        raise ValueError("diagnostic capacity exceeded")
    if not sealed and timer.used_bytes+room >= RAW_LIMIT:
        raise Pause("insufficient room for all diagnostic records")
    files = {}
    new = peak = 0
    largest = total = 0.
    selected = set(manifest["jobs"])
    for group in groups(ctx.cfg):
        timer.between()
        key = label(group)
        if key not in selected:
            continue
        registered, _, _ = load(ctx, group, lock["files"][key])
        path = base/(key+".json.gz")
        if path.is_file():
            data = read_json(path)
            validate(data, key, manifest["digest"], registered)
        elif sealed or check:
            raise ValueError("missing training evidence " + key)
        else:
            if limit is not None and new >= limit:
                return None
            data = produce(timer, ctx, group, registered, manifest["digest"])
            validate(data, key, manifest["digest"], registered)
            content = gzip.compress(canonical(data), compresslevel=8, mtime=0)
            if len(content) > room:
                raise Pause("diagnostic capacity reached")
            store(path, content, timer)
            room -= len(content)
            new += 1
            checkpoint(timer.root, command, folder.name, key, len(files)+1, len(manifest["jobs"]))
            if new % 6 == 1:
                print(key, len(files)+1, "batches checked", len(content), "bytes", flush=True)
        files[key] = hash_file(path)
        results.add(group[0], registered, data["contributions"])
        peak = max(peak, data["peak"] or 0)
        largest = max(largest, data["seconds"])
        total += data["seconds"]
    timer.between()
    if set(files) != set(manifest["jobs"]) or {p.name for p in base.glob("*.json.gz")} != {
            k+".json.gz" for k in files}:
        raise ValueError("different set of diagnostic records")
    summary = envelope(dict(manifest=manifest["digest"], files=files, peak=peak, longest=largest,
                            seconds=total, **results.stats()))
    if not sealed and len(canonical(summary))+1 > room:
        raise Pause("summary exceeds diagnostic allowance")
    store(page, summary, timer, create=not sealed)
    print("Checked", folder.name, len(files), "registered pairs",
          new, "new batches", "peak", peak, "longest", largest, flush=True)
    return summary, results
