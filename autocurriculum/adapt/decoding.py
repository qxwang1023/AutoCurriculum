"""Independent row reconstruction shared by the auditor and the evaluator."""
from importlib import import_module

from ..feedback.learner import module_name
from ..practice.decode import fuel_key


def row_function(spec):
    if spec["kind"] == "energy":
        return fuel_key(spec)
    name = module_name("decode", spec["kind"])
    return import_module("." + name, __package__).decode(spec)
