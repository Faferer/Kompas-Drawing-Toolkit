import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('mcp_version_check', ROOT / 'mcp_version_check.py')
mvc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mvc)


class McpVersionTests(unittest.TestCase):
    def test_parse_version(self):
        self.assertEqual(mvc.parse_version('v0.22.0'), (0, 22, 0))
        self.assertEqual(mvc.parse_version('0.19.0-rc1'), (0, 19, 0))
        self.assertIsNone(mvc.parse_version('dev'))

    def test_compare_versions(self):
        self.assertEqual(mvc.compare_versions('0.19.0', '0.22.0'), -1)
        self.assertEqual(mvc.compare_versions('v0.22.0', '0.22.0'), 0)
        self.assertEqual(mvc.compare_versions('0.23.0', '0.22.0'), 1)
        self.assertIsNone(mvc.compare_versions('dev', '0.22.0'))

    def test_format_status(self):
        s = mvc.format_status({'status': 'outdated', 'installed': '0.19.0', 'latest': '0.22.0',
                               'url': 'https://github.com/SergeySklyarov/Kompas3D-MCP/releases/tag/v0.22.0'})
        self.assertIn('0.19.0', s)
        self.assertIn('0.22.0', s)
        self.assertIn('ОБНОВЛЕНИЕ', s)
        ok = mvc.format_status({'status': 'up_to_date', 'installed': '0.22.0', 'latest': '0.22.0'})
        self.assertIn('OK', ok)


if __name__ == '__main__':
    unittest.main()
