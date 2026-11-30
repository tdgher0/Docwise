import unittest

from pydantic import ValidationError

from app.settings import Settings


class ProductionSettingsTests(unittest.TestCase):
    def test_production_requires_read_only_demo(self):
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                environment="production",
                allowed_origins="https://demo.example",
                allowed_hosts="api.example",
                chat_provider="gemini",
                gemini_api_key="configured-for-test",
            )

    def test_production_requires_gemini_key(self):
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                environment="production",
                allowed_origins="https://demo.example",
                allowed_hosts="api.example",
                demo_read_only=True,
                chat_provider="gemini",
            )

    def test_production_requires_https_origin_and_non_development_host(self):
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                environment="production",
                allowed_origins="http://demo.example",
                allowed_hosts="localhost",
                demo_read_only=True,
                chat_provider="gemini",
                gemini_api_key="configured-for-test",
            )

    def test_production_rejects_unreplaced_hosting_template_origin(self):
        with self.assertRaisesRegex(ValidationError, "Replace the ALLOWED_ORIGINS placeholder"):
            Settings(
                _env_file=None,
                environment="production",
                allowed_origins="https://replace-with-your-vercel-domain.vercel.app",
                allowed_hosts="api.example",
                temporary_workspaces_enabled=True,
                demo_read_only=False,
                chat_provider="gemini",
                gemini_api_key="configured-for-test",
            )

    def test_production_accepts_the_explicit_temporary_workspace_profile(self):
        configured = Settings(
            _env_file=None,
            environment="production",
            allowed_origins="https://demo.example",
            allowed_hosts="api.example",
            temporary_workspaces_enabled=True,
            demo_read_only=False,
            chat_provider="gemini",
            gemini_api_key="configured-for-test",
        )
        self.assertTrue(configured.temporary_workspaces_enabled)

    def test_wildcard_origins_are_rejected(self):
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, allowed_origins="*")

    def test_explicit_allowlists_are_normalized(self):
        configured = Settings(
            _env_file=None,
            allowed_origins=" https://demo.example, http://localhost:3000 ",
            allowed_hosts=" api.example, localhost ",
        )
        self.assertEqual(configured.allowed_origin_list, ["https://demo.example", "http://localhost:3000"])
        self.assertEqual(configured.allowed_host_list, ["api.example", "localhost"])


if __name__ == "__main__":
    unittest.main()
