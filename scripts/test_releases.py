import unittest

import releases


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.repository: dict = {
            'latestRelease': {'tagName': 'v1.1.0', 'isDraft': False, 'isPrerelease': False},
            'releases': {'nodes': [{'tagName': 'v1.3.0-preview.1', 'isDraft': False,
                                    'isPrerelease': True}]},
        }

    def test_stable_has_priority_over_preview(self):
        link = releases.version_link('codex-chime', self.repository)
        self.assertEqual(link, '[v1.1.0](https://github.com/xxvcc/codex-chime/releases/tag/v1.1.0)')

    def test_preview_is_labeled(self):
        self.repository['latestRelease'] = None
        link = releases.version_link('codex-chime', self.repository)
        self.assertIn('预览', link)
        self.assertIn('v1.3.0-preview.1', link)

    def test_missing_release_stops_update(self):
        self.repository['latestRelease'] = None
        self.repository['releases']['nodes'][0]['isDraft'] = True
        with self.assertRaises(ValueError):
            releases.version_link('codex-chime', self.repository)

    def test_malformed_tag_is_rejected(self):
        self.repository['latestRelease']['tagName'] = 'v1](extra)'
        with self.assertRaises(ValueError):
            releases.version_link('codex-chime', self.repository)

    def test_only_bounded_section_changes(self):
        before = 'start\n<!-- releases:start -->\nold\n<!-- releases:end -->\nend'
        after = releases.replace_section(before, 'new')
        self.assertEqual(after, before.replace('old', 'new'))
        self.assertEqual(releases.replace_section(after, 'new'), after)
        for broken in [before * 2, 'no markers', '<!-- releases:end --><!-- releases:start -->']:
            with self.assertRaises(ValueError):
                releases.replace_section(broken, 'new')


if __name__ == '__main__':
    unittest.main()
