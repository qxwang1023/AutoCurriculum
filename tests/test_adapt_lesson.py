from unittest import TestCase

from autocurriculum.adapt.lesson import menu


class LessonTests(TestCase):
    def test_menu_reports_what_was_known_and_no_future_assignments(self):
        from types import SimpleNamespace
        key = (15, -4, 5)
        student = SimpleNamespace(most_recent=[[2, 1, "residual"], [3, -1, "unseen"]],
                                  by_origin=[{2: key}], fits={key: [.2, .3, .25]},
                                  coasts={key: 1}, expected=lambda k, a: .45)
        proof = {key: dict(lesson=17, step=94, fuel=9)}
        entries = menu(student, 0, proof)
        self.assertEqual(entries[0]["target"], .45)
        self.assertEqual(entries[0]["best"], 1)
        self.assertEqual(entries[0]["source"]["fuel"], 9)
        self.assertEqual(set(entries[1]), {"id", "cost", "cue", "coasts"})
        student.fits[key][1] = .8
        self.assertEqual(entries[0]["estimates"][1], .3)
