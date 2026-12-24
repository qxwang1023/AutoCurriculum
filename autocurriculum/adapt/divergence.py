"""Locate the first differing recorded move in discordant B5 endpoint pairs."""
from .coverage import support


def recorded(token):
    """Return the recorded landing bit, commands and legal maximizing masks."""
    main, separator, extra = token.partition("/")
    text = main[2:]
    if (not text or main[1] not in "01" or set(text) - set("012")
            or separator and (not extra or len(extra) != len(text)-1)):
        raise ValueError("incomplete discordant flight")
    masks = [int(main[0])]
    masks.extend(map(int, extra) if separator else (1 << int(x) for x in text[1:]))
    for digit, mask in zip(text, masks, strict=True):
        if not 0 <= mask < 8 or (1 << int(digit)) != ((mask & -mask) or 1):
            raise ValueError("incorrect preferred move")
    return main[1] == "1", text, masks


def first_difference(origin, a, b, failure):
    """The shared path to this decision is feasible because one recorded path lands."""
    won, left, lm = recorded(a)
    other, right, rm = recorded(b)
    if won == other or failure["path"] != (right if won else left):
        raise ValueError("wrong winner or error path")
    h, v, f = origin
    for j, (x, y) in enumerate(zip(left, right)):
        x, y = int(x), int(y)
        if max(x, y) > f or max(lm[j], rm[j]) >= 1 << min(3, f+1):
            raise ValueError("unaffordable action in recorded prefix")
        if x != y:
            loser, winner = (y, x) if won else (x, y)
            mask = rm[j] if won else lm[j]
            error = failure["first"]
            if error < j+1:
                raise ValueError("reported failure before shared flight diverges")
            if error == j+1 and (failure["state"] != [h, v, f] or failure["action"] != loser
                                 or failure["mask"] != mask or loser in failure["possible"]
                                 or winner not in failure["possible"]):
                raise ValueError("incorrect evidence at first divergence")
            return dict(first=j+1, state=[h, v, f], won=won, left=[x, lm[j]], right=[y, rm[j]], error=error)
        v += x-1
        h += v
        f -= x
        if not 1 <= h <= 40:
            raise ValueError("shared flight already ended")
    raise ValueError("discordant landings without an action difference")


def export(view):
    """Include stable identifiers and replay coordinates without embedding local URLs."""
    for comparison, events in view["flights"]["differences"].items():
        a, b = comparison.split("-")
        for event in events:
            split, slot, i = (event[k] for k in ("split", "slot", "task"))
            seed = view["config"]["splits"][split][slot]
            h, v, f = event["state"]
            first = event["first"]
            left, right = event["left"], event["right"]
            yield dict(split=split, seed=seed, b5_number=i+1, left=a, right=b,
                       winner=a if event["won"] else b, step=40000, first_difference=first,
                       height_before=h, speed_before=v, fuel_before=f,
                       left_action=left[0], left_mask=left[1], left_support=support(left[1]),
                       right_action=right[0], right_mask=right[1], right_support=support(right[1]),
                       first_irreversible=event["error"], immediate=int(event["error"] == first))
