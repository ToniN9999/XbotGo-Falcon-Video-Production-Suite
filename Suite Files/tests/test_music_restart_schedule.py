import unittest

import falcon_combined_export as combined


class MusicRestartScheduleTests(unittest.TestCase):
    def test_track_restarts_at_last_transition_before_natural_end_only(self):
        # A 4:35 track ends just after the 4:34 transition. The second copy
        # then runs to the end of the 5:41 video; the 5:23 transition must not
        # trigger an unnecessary third start.
        schedule = combined._music_restart_schedule(
            total_duration=341.0,
            music_duration=275.0,
            transition_midpoints=[274.0, 323.0],
        )
        self.assertEqual(schedule, [(0.0, 274.0), (274.0, 341.0)])

    def test_track_end_without_prior_transition_defers_to_next_transition(self):
        schedule = combined._music_restart_schedule(
            total_duration=600.0,
            music_duration=100.0,
            transition_midpoints=[125.0, 225.0, 325.0],
        )
        self.assertEqual(
            schedule,
            [(0.0, 125.0), (125.0, 225.0), (225.0, 325.0),
             (325.0, 425.0), (425.0, 525.0), (525.0, 600.0)],
        )

    def test_no_restart_when_track_is_longer_than_output(self):
        self.assertEqual(
            combined._music_restart_schedule(200.0, 275.0, [100.0, 150.0]),
            [(0.0, 200.0)],
        )

    def test_no_transitions_restarts_at_natural_track_end(self):
        self.assertEqual(
            combined._music_restart_schedule(600.0, 275.0, []),
            [(0.0, 275.0), (275.0, 550.0), (550.0, 600.0)],
        )


if __name__ == "__main__":
    unittest.main()
