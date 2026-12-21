"""回归：安装脚本生成的启动脚本必须自带目标目录，不依赖位置参数。"""

import os
import re
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "install.sh")


def heredoc_bodies():
    text = open(SCRIPT, encoding="utf-8").read()
    return {
        os.path.basename(m.group(1)): m.group(2)
        for m in re.finditer(r'cat > "([^"]+)" << EOF\n(.*?)\nEOF', text, re.S)
    }


class TestLauncherScripts(unittest.TestCase):
    def test_launchers_cd_into_concrete_directories(self):
        blocks = heredoc_bodies()
        self.assertEqual(set(blocks), {"start-chat2api.sh", "start-client.sh"})
        self.assertIn('cd "$CHAT2API_DIR"', blocks["start-chat2api.sh"])
        self.assertIn('cd "$CLIENT_DIR"', blocks["start-client.sh"])
        for name, body in blocks.items():
            self.assertNotIn("$1", body, name)

    def test_generated_scripts_are_valid_shell(self):
        for name, body in heredoc_bodies().items():
            with self.subTest(name=name):
                expanded = (body.replace("$CHAT2API_DIR", "/tmp/chat2api")
                                .replace("$CLIENT_DIR", "/tmp/client"))
                with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False) as f:
                    f.write(expanded)
                    path = f.name
                try:
                    subprocess.run(["bash", "-n", path], check=True)
                    self.assertIn('cd "/tmp/', open(path, encoding="utf-8").read())
                finally:
                    os.unlink(path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
