"""Inspect completed D trials without reading validation or confirmation outcomes."""
import os
for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from autocurriculum.codec import ROOT
from autocurriculum.multi.design import study
from autocurriculum.multi.evidence import design_rows
from autocurriculum.runtime import Budget, exclusive


def main():
    print("Python",sys.executable,"| D only, synthetic/offline | CPU threads=1")
    timer = Budget(2,ROOT,allow_acceptance=True)
    timer.between()
    with exclusive(ROOT):
        data = design_rows(study()[0],ROOT,timer.between)
    print("ID   area     end      merit   positive D A/E    B1..B5 area                  B5 per 8k steps")
    for x in sorted(data["designs"],key=lambda x:(-x["score"],x["id"])):
        t = x["active"]
        pos = [sum(z>0 for z in x["delta"][k]["splits"].values()) for k in ("auc","end")]
        print(x["id"],f"{t['auc']:.5f}  {t['end']:.5f}  {x['score']:.5f}     {pos[0]}/{pos[1]}      ",
              " ".join(f"{v*100:5.2f}" for v in t["bucket_area"]),
              "  "," ".join(f"{v[4]*100:4.1f}" for v in t["phase_share"]))


if __name__=="__main__":
    main()
