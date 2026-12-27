"""Check the extracted 031 implementation against the existing data, in place.

Prepare a new extraction once with tools/package.py 031 --check-report --restore.
This helper never extracts, changes a run, rebuilds an output on disk or trains.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
STAGES = ("source","audit","replay","analyze","uniform","extension","history","fresh","findings","report")


def verify_tree(root,v,guard,*,compare_checkout=True):
    """Treat even extra bytecode in the restored tree as a verification failure."""
    folder = root/"versions"/v
    code = root/".work"/("restore-"+v)
    if not code.is_dir() or code.resolve()!=code:
        raise ValueError("expected a separate unlinked extraction in .work/restore-"+v)
    data = json.loads((folder/"manifest.json").read_text(encoding="utf8"))
    if data["version"]!=v or sha256((folder/"source.zip").read_bytes()).hexdigest()!=data["sha256"]:
        raise ValueError("wrong archive for "+v)
    seen = set()
    pending = [code]
    while pending:
        for p in pending.pop().iterdir():
            guard()
            if p.is_symlink() or getattr(p,"is_junction",lambda:False)() or p.resolve()!=p:
                raise ValueError("linked extraction")
            if p.is_dir():
                pending.append(p)
                continue
            k = p.relative_to(code).as_posix()
            sha = data["sources"].get(k)
            if not sha or sha256(p.read_bytes()).hexdigest()!=sha:
                raise ValueError("unexpected or changed member "+k)
            if compare_checkout and sha256((root/k).read_bytes()).hexdigest()!=sha:
                raise ValueError("checkout differs for "+k)
            seen.add(k)
    if seen!=set(data["sources"]):
        raise ValueError("incomplete extraction")
    return code,len(seen)


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=STAGES)
    p.add_argument("--minutes",type=float,default=90)
    args = p.parse_args()
    args.verify,args.resume,args.max_batches = True,False,None
    sys.dont_write_bytecode = True
    sys.path.insert(0,str(ROOT))
    from autocurriculum.orders.budget import ReplayBudget
    from autocurriculum.runtime import exclusive,working_set_peak

    timer = ReplayBudget(args.minutes,root=ROOT,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            code,n = verify_tree(ROOT,"031",timer.check)
            print("All",n,"source files identical. Reusing indexed inputs in place.")
        # Only the command-line process changes its import path. The original
        # bootstrap keeps the lock and clock while the verified package runs.
        with timer.batch():
            for name in tuple(sys.modules):
                if name=="autocurriculum" or name.startswith("autocurriculum."):
                    del sys.modules[name]
            sys.path[0] = str(code)
            from autocurriculum.orders import cli,report
            original = report.render
            def from_bundle(root,data,policies,files):
                if root!=ROOT:
                    raise ValueError("unexpected study root")
                return original(code,data,policies,files)
            report.render = from_bundle
        if args.stage!="source":
            cli.run(args,timer)
        with timer.batch():
            modules = [mod for k,mod in sys.modules.items()
                       if k=="autocurriculum" or k.startswith("autocurriculum.")]
            for mod in modules:
                if not Path(mod.__file__).resolve().is_relative_to(code):
                    raise ValueError("mixed source roots "+str(mod.__file__))
            print("Loaded",len(modules),"modules from the verified extraction")
        print("Verified 031",args.stage,"batches",timer.batches,"elapsed",round(monotonic()-START,3),
              "longest",round(timer.max_elapsed,3),"peak",working_set_peak())


if __name__=="__main__":
    main()
