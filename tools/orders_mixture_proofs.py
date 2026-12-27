"""Short integer certificates for strict win counts on the whole probability simplex."""
from hashlib import sha256
from itertools import combinations
from math import comb, gcd
from tools.orders_reference import ensure


def determinant(matrix):
    """Evaluate a determinant by column subsets. This code has no simplex intersections."""
    n = len(matrix)
    ensure(all(len(line)==n for line in matrix), "square determinant")
    dp = {0:1}
    for line in matrix:
        nxt = {}
        for used, coefficient in dp.items():
            if not coefficient:
                continue
            for k,x in enumerate(line):
                bit = 1 << k
                if not x or used & bit:
                    continue
                sign = -1 if (used >> (k+1)).bit_count()%2 else 1
                subset = used | bit
                nxt[subset] = nxt.get(subset,0)+sign*coefficient*x
        dp = nxt
    return dp.get((1<<n)-1,0)


def solve(matrix, target):
    """Cramer's rule. Only strictly positive integer multipliers are useful."""
    denominator = determinant(matrix)
    if denominator == 0:
        return None
    out = []
    for j in range(len(matrix)):
        replace = [line[:j]+(value,)+line[j+1:] for line,value in zip(matrix,target,strict=True)]
        value = determinant(replace)
        if value*denominator <= 0:
            return None
        out.append(abs(value))
    g = gcd(*out)
    return tuple(x//g for x in out)


def witness(subset, n, min_bound, guard):
    """Min proof forbids all nonpositive. Max proof forbids all strictly positive."""
    def qualifies(ids, coeff):
        if coeff is None:
            return False
        for o in range(n):
            v = sum(c*subset[i][o] for i,c in zip(ids,coeff,strict=True))
            if (v <= 0 if min_bound else v > 0):
                return False
        return True

    probes = 0
    for size in range(1,min(len(subset),n+int(not min_bound))+1):
        for ids in combinations(range(len(subset)),size):
            unit = (1,)*size
            if qualifies(ids,unit):
                return ids, unit, probes
            for columns in combinations(range(n),size if min_bound else size-1):
                probes += 1
                if probes%128 == 0:
                    guard()
                ensure(probes <= 50000, "split dual certificate into parts")
                matrix = [tuple(subset[i][o] for i in ids) for o in columns]
                if min_bound:
                    target = unit
                else:
                    matrix.append(unit)
                    target = (0,)*(size-1)+(1,)
                value = solve(matrix,target)
                if qualifies(ids,value):
                    return ids,value,probes
    raise ValueError("no nonnegative integer certificate for claimed bound")


def certify(rows,mode,count,weights,guard=lambda:None):
    """Confirm an actual attaining probability vector and rule out every better count."""
    ensure(mode in ("min","max") and len(weights)==len(rows[0]) and
           all(type(x) is int and x>=0 for x in weights) and sum(weights)>0, "simplex witness")
    score = lambda r: sum(v*w for v,w in zip(r,weights,strict=True))
    ensure(sum(score(row)>0 for row in rows) == count, "wrong witness")
    lower = mode == "min"
    if lower:
        base = sum(min(r)>0 for r in rows)
        unknown = tuple(i for i,r in enumerate(rows) if min(r)<=0<max(r))
        take = len(unknown)-(count-base)+1
    else:
        base = sum(min(r)>=0 and max(r)>0 for r in rows)
        unknown = tuple(i for i,r in enumerate(rows) if min(r)<0<max(r))
        take = count-base+1
    ensure(1 <= take <= len(unknown)+1, "inconsistent proposed optimum")
    checks = comb(len(unknown),take)
    ensure(checks <= 10000, "certificate count over declared envelope")
    proof = sha256()
    total = multiple = probes = width = 0
    for subset in combinations(unknown,take):
        guard()
        indices,factors,attempts = witness([rows[i] for i in subset],len(weights),lower,guard)
        actual = tuple(subset[i] for i in indices)
        # Verify only the certificate, without assuming the solver found a vertex.
        ensure(set(actual)<=set(subset) and len(actual)==len(factors) and
               all(type(z) is int and z>0 for z in factors), "certificate weights")
        combined = [sum(z*element for z,element in zip(factors,column,strict=True))
                    for column in zip(*(rows[i] for i in actual),strict=True)]
        ensure(min(combined)>0 if lower else max(combined)<=0, "certificate signs")
        total += 1
        probes += attempts
        multiple += int(len(set(factors))>1)
        width = max(width,len(indices))
        proof.update(repr((mode,subset,actual,factors,combined)).encode("ascii"))
    ensure(total == checks, "missed alternative")
    return dict(base=base,candidates=len(unknown),subset_size=take,
                certificates=total,nonuniform=multiple,max_support=width,
                probes=probes,sha256=proof.hexdigest() if checks else None)
