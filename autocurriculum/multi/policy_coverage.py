"""A coverage ablation. Shuffle only training indices, without seeing their states."""
from random import Random

from .policy_balance import Policy as ErrorPolicy


class Policy(ErrorPolicy):
    def __init__(self, sizes, settings):
        super().__init__(sizes, settings)
        self.sizes = tuple(sizes)
        self.bags = [[] for _ in sizes]
        self.streams = None

    def revisit(self, bucket, rng):
        # The engine suffix "_revisit" means a teacher-specified index.
        # A new cycle contains every index once, in a fresh order. Each
        # bucket gets a separate RNG, so feedback cannot alter its shuffle.
        if self.streams is None:
            self.streams = [Random(rng.getrandbits(128)) for _ in self.sizes]
        bag = self.bags[bucket]
        if not bag:
            bag.extend(range(self.sizes[bucket]))
            self.streams[bucket].shuffle(bag)
        return bag.pop()
