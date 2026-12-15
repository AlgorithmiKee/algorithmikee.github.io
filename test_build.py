import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import build


class FindNodeTests(unittest.TestCase):
    def test_uses_node_from_path(self):
        with patch("build.shutil.which", return_value="/installed/node"):
            self.assertEqual(build.find_node(), "/installed/node")

    def test_uses_node_from_active_conda_environment(self):
        with tempfile.TemporaryDirectory() as temp:
            prefix = Path(temp)
            node = prefix / ("node.exe" if os.name == "nt" else "bin/node")
            node.parent.mkdir(parents=True, exist_ok=True)
            node.touch()
            with (
                patch("build.shutil.which", return_value=None),
                patch.dict(os.environ, {"CONDA_PREFIX": str(prefix)}),
            ):
                self.assertEqual(build.find_node(), str(node))

    def test_explains_how_to_install_missing_node(self):
        with patch("build.shutil.which", return_value=None), patch.dict(
            os.environ, {}, clear=True
        ):
            with self.assertRaisesRegex(SystemExit, "Install Node.js 22"):
                build.find_node()


class RenameDirectoryTests(unittest.TestCase):
    def test_retries_transient_windows_permission_error(self):
        source = Mock()
        destination = Path("destination")
        source.rename.side_effect = [PermissionError(), None]
        with (
            patch("build.os.name", "nt"),
            patch("build.time.sleep") as sleep,
        ):
            build.rename_directory(source, destination)
        self.assertEqual(source.rename.call_count, 2)
        sleep.assert_called_once_with(0.1)


if __name__ == "__main__":
    unittest.main()
