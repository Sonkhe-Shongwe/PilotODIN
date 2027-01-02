"""Inert metadata tests; no native program or GGUF is opened."""
import copy
import unittest

from desktop.static_inference_profile import static_manifest_fields


class StaticInferenceProfileTests(unittest.TestCase):
    def setUp(self):
        self.expected = {
            "runtime_profile": "static-b12864",
            "dlls": {},
            "model": {
                "bytes": 1282439264,
                "sha256": "d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5",
            },
        }

    def test_exact_profile(self):
        before = copy.deepcopy(self.expected)
        self.assertEqual(static_manifest_fields(self.expected), {
            "schema_version": 2, "runtime_profile": "static-b12864", "model_bytes": 1282439264,
        })
        self.assertEqual(self.expected, before)

    def test_unknown_profile(self):
        for profile in (None, "dynamic", "static-b10344"):
            with self.subTest(profile=profile), self.assertRaisesRegex(ValueError, "UNKNOWN_STATIC"):
                static_manifest_fields(dict(self.expected, runtime_profile=profile))

    def test_dll_inventory_must_be_exactly_empty(self):
        for dlls in ([], None, {"fake.dll": {}}):
            with self.subTest(dlls=dlls), self.assertRaisesRegex(ValueError, "STATIC_PRIVATE_DLLS"):
                static_manifest_fields(dict(self.expected, dlls=dlls))

    def test_model_size_and_digest_are_pinned(self):
        for model in ({}, {**self.expected["model"], "bytes": 1},
                      {**self.expected["model"], "sha256": "0" * 64}):
            with self.subTest(model=model), self.assertRaisesRegex(ValueError, "STATIC_MODEL_PIN"):
                static_manifest_fields(dict(self.expected, model=model))


if __name__ == "__main__":
    unittest.main()
