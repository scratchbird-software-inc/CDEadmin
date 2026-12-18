"""The PostgreSQL admission policy follows the project's support policy."""
import sys
import unittest
from datetime import date
from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

from pgadmin.cdeadmin.providers.postgresql import (  # noqa: E402
    support_policy as policy,
)


class SupportTableTests(unittest.TestCase):
    def test_every_major_has_five_years_of_support_ending_in_november(self):
        # https://www.postgresql.org/support/versioning/: five years of
        # minor releases, the final one in the November five years after
        # the initial release.
        for major, (initial, final) in policy.SUPPORTED_MAJORS.items():
            self.assertEqual(final.year, initial.year + 5, major)
            self.assertEqual(final.month, 11, major)
            self.assertLess(initial, final, major)

    def test_majors_are_contiguous_and_dated_in_order(self):
        majors = sorted(policy.SUPPORTED_MAJORS)
        self.assertEqual(majors, list(range(majors[0], majors[-1] + 1)))
        initials = [policy.SUPPORTED_MAJORS[m][0] for m in majors]
        self.assertEqual(initials, sorted(initials))

    def test_policy_snapshot_is_dated(self):
        self.assertIsInstance(policy.POLICY_READ_ON, date)
        # A snapshot older than its newest major's support window would
        # admit versions the project may have retired.
        newest_final = max(f for (_i, f) in policy.SUPPORTED_MAJORS.values())
        self.assertLess(policy.POLICY_READ_ON, newest_final)


class VersionReadingTests(unittest.TestCase):
    def test_reads_libpq_integers_and_public_text(self):
        self.assertEqual((18, 3), policy.runtime_major_minor(180003))
        self.assertEqual((16, 15), policy.runtime_major_minor(160015))
        self.assertEqual((18, 3), policy.runtime_major_minor('18.3'))
        self.assertEqual((14, 0), policy.runtime_major_minor('14'))
        self.assertEqual('16.15', policy.public_version(160015))

    def test_unreadable_values_are_reported_not_guessed(self):
        self.assertIsNone(policy.runtime_major_minor('latest'))
        self.assertIsNone(policy.runtime_major_minor(True))
        self.assertIsNone(policy.runtime_major_minor(90605))
        self.assertEqual('unreadable', policy.support_state('latest'))


class AdmissionTests(unittest.TestCase):
    # The current date, not a fixed one: the expectations are derived from the
    # table so the test stays correct as majors reach end of life.
    TODAY = date.today()

    def _supported(self):
        return [m for m, (_i, f) in sorted(policy.SUPPORTED_MAJORS.items())
                if self.TODAY <= f]

    def _retired(self):
        return [m for m, (_i, f) in sorted(policy.SUPPORTED_MAJORS.items())
                if self.TODAY > f]

    def test_the_snapshot_is_not_in_the_future(self):
        self.assertLessEqual(policy.POLICY_READ_ON, self.TODAY)

    def test_the_table_lists_a_major_the_project_has_released(self):
        # Fails when the newest major in the table has been superseded by a
        # major whose initial release is already past, i.e. the table was not
        # refreshed from https://www.postgresql.org/support/versioning/.
        newest = max(policy.SUPPORTED_MAJORS)
        self.assertLessEqual(policy.SUPPORTED_MAJORS[newest][0],
                             max(self.TODAY, policy.POLICY_READ_ON))
        self.assertIn(newest, policy.SUPPORTED_MAJORS)

    def test_19_is_listed_and_5_years_supported(self):
        # Versioning page read 2026-12-17: 19 released 2026-11-19.
        self.assertEqual(policy.SUPPORTED_MAJORS[19],
                         (date(2026, 11, 19), date(2031, 11, 19)))

    def test_admits_every_version_the_project_supports_today(self):
        self.assertTrue(self._supported())
        for major in self._supported():
            for minor in (0, 3, 20):
                self.assertIsNone(
                    policy.admission_error(major * 10000 + minor, self.TODAY),
                    (major, minor))
            self.assertIsNone(policy.admission_error('%d.9' % major,
                                                     self.TODAY), major)

    def test_refuses_every_major_past_its_final_release(self):
        for major in self._retired():
            final = policy.SUPPORTED_MAJORS[major][1].isoformat()
            error = policy.admission_error(major * 10000 + 22, self.TODAY)
            self.assertIn('%d.22' % major, error)
            self.assertIn('no longer supported', error)
            self.assertIn(final, error)

    def test_13_is_retired_since_2025_11_13(self):
        error = policy.admission_error(130022, date(2026, 12, 17))
        self.assertIn('2025-11-13', error)

    def test_the_window_closes_on_the_final_release_date(self):
        final = policy.SUPPORTED_MAJORS[14][1]
        self.assertEqual('supported', policy.support_state(140020, final))
        day_after = date(final.year, final.month, final.day + 1)
        self.assertEqual('end_of_life',
                         policy.support_state(140020, day_after))

    def test_a_major_outside_the_table_is_refused_with_the_snapshot_date(self):
        newer = max(policy.SUPPORTED_MAJORS) + 1
        error = policy.admission_error(newer * 10000, self.TODAY)
        self.assertIn('%d.0' % newer, error)
        self.assertIn(policy.POLICY_READ_ON.isoformat(), error)
        self.assertIn('support_policy.py', error)
        older = min(policy.SUPPORTED_MAJORS) - 1
        self.assertIn('%d.22' % older,
                      policy.admission_error(older * 10000 + 22, self.TODAY))

    def test_capabilities_list_the_supported_majors_today(self):
        caps = policy.effective_capabilities_for_version(180003, self.TODAY)
        self.assertEqual(caps['supported_majors'], self._supported())
        self.assertEqual(caps['minimum_supported_version'],
                         '%d.0' % self._supported()[0])


if __name__ == '__main__':
    unittest.main()
