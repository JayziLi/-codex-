from pathlib import Path
import unittest


class InstallScriptTests(unittest.TestCase):
    def test_installer_targets_only_the_published_pet_files(self) -> None:
        script = Path("install.ps1").read_text(encoding="utf-8")

        self.assertIn("codex-pet/pet.json", script)
        self.assertIn("codex-pet/spritesheet.webp", script)
        self.assertIn("little-remielle", script)
        self.assertIn(".installing", script)
        self.assertIn("curl.exe", script)
        self.assertNotIn("Invoke-WebRequest", script)


if __name__ == "__main__":
    unittest.main()
