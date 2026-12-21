import importlib.util
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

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

    def test_installed_version_imports_toolkit_mcp_client_for_custom_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            mcp_dir = Path(tmp)
            (mcp_dir / 'KompasMcp.Host.exe').write_bytes(b'')
            (mcp_dir / 'kompas-mcp.json').write_text('{}', encoding='utf-8')

            fake_mcp = mock.MagicMock()
            fake_mcp.__enter__.return_value = fake_mcp
            fake_mcp.init.return_value = {'serverInfo': {'version': '0.22.0'}}

            fake_module = mock.Mock(Mcp=mock.Mock(return_value=fake_mcp))
            with mock.patch.dict(sys.modules, {'mcp_client': fake_module}):
                res = mvc.installed_version(mcp_dir=mcp_dir, timeout=12)
            self.assertEqual(res['version'], '0.22.0')
            self.assertEqual(res['source'], 'mcp initialize')
            fake_mcp.init.assert_called_once_with(timeout=12)

    def test_read_cache_rejects_future_timestamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_file = Path(tmp) / 'cache.json'
            cache_file.write_text(json.dumps({'version': '0.22.0', 'checked_at': time.time() + 3600}), encoding='utf-8')
            with mock.patch.object(mvc, '_cache_path', return_value=cache_file):
                self.assertIsNone(mvc._read_cache(max_age=60))


if __name__ == '__main__':
    unittest.main()
