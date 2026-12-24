"""No logged action or future outcome may be an input to lesson playback."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from autocurriculum.adapt.confirmation import open_trial
from autocurriculum.adapt.course import course_path, inspect, offsets, reproduce, validate
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import ROOT, fingerprint, read_json


class CourseTests(TestCase):
    def setUp(self):
        lessons = [[2, 7]]*2000
        self.header = dict(tape=fingerprint(lessons), seed=19)
        self.item = dict(self.header, lessons=lessons, starts=list(range(0, 40000, 20)))
        self.item["digest"] = fingerprint(self.item)

    def test_valid_and_corrupted_sequences(self):
        validate(self.item, self.header, 2000)
        values = ({"seed": 17}, {"result": "soft"}, {"starts": self.item["starts"][:-1]},
                  {"starts": [0]*2000}, {"lessons": [[0, 1]]*2000})
        for changes in values:
            example = dict(self.item, **changes)
            example.pop("digest")
            example["digest"] = fingerprint(example)
            with self.assertRaises(ValueError):
                validate(example, self.header, 2000)

    def test_reject_extra_actions_and_cross_directory_writes(self):
        with self.assertRaises(ValueError):
            list(offsets([(0, 0, "012", "soft")]))
        for name in ("runs/1042/config.json", "exports/../runs/9999/x.json", "exports/notes.md",
                     "exports/.internal.json", "configs/adapt.json"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                course_path(ROOT, name, writing=True)
        self.assertEqual(course_path(ROOT, "exports/lessons.json", writing=True), ROOT/"exports/lessons.json")

    def test_published_schedule_needs_no_teacher_or_score_call(self):
        path = ROOT/"runs/1042/course.json"
        if not path.is_file():
            self.skipTest("requires the recorded LH course")
        timer = SeriesBudget(2, allow_acceptance=True)
        ctx = open_trial(timer, "1042")
        body = read_json(path)
        self.assertTrue({"lessons", "starts", "learning", "tape"} <= body.keys())
        self.assertFalse({"policy", "records", "commands", "scores", "snapshots"} & body.keys())
        with (patch("autocurriculum.feedback.engine.Classroom", side_effect=AssertionError("called a teacher")),
              patch("autocurriculum.adapt.score.evaluate", side_effect=AssertionError("scored a student"))):
            self.assertTrue(reproduce(timer, ctx, body))
        altered = deepcopy(body)
        altered["lessons"][0][0] = (altered["lessons"][0][0]+1)%5
        altered.pop("digest")
        altered["digest"] = fingerprint(altered)
        with self.assertRaisesRegex(ValueError, "unregistered lesson"):
            inspect(timer, ctx, altered)
