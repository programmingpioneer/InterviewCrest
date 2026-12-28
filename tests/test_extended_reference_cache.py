"""Cache bounds and semantics for version-frozen deterministic regexes."""
import re
import unittest

from app.modules.evaluation import extended_reference as extended


class CompiledRuleCacheTests(unittest.TestCase):
    def test_repeat_role_validation_reuses_bounded_compilation(self):
        self.assertTrue(hasattr(extended, "_compiled"), "Missing bounded regex cache")
        cache = extended._compiled
        cache.cache_clear()
        first = extended.full_role_specs("data-scientist", "balanced", "")
        self.assertTrue(first)
        initial = cache.cache_info()
        self.assertGreater(initial.misses, 0)
        second = extended.full_role_specs("data-scientist", "balanced", "")
        again = cache.cache_info()
        self.assertEqual(again.misses, initial.misses)
        self.assertGreater(again.hits, initial.hits)
        self.assertEqual(first, second)
        self.assertEqual(again.maxsize, 4096)
        # Rule data returned to a new interview must remain detached.
        key = next(iter(first))
        first[key]["checks"][0]["label"] = "changed locally"
        self.assertNotEqual(first, extended.full_role_specs("data-scientist", "balanced", ""))

    def test_invalid_regex_still_fails_closed(self):
        malformed = {"outline":"example", "checks":[{"label":"A", "pattern":"["},{"label":"B","pattern":"test example"}]}
        self.assertFalse(extended.valid_spec(malformed))
        self.assertIsNone(extended.evaluate("test example", "question", malformed))

    def test_compilation_preserves_original_casefolded_pattern(self):
        pattern = r"(?=.*\btest\b).{12,400}"
        text = "I would TEST an example."
        self.assertTrue(hasattr(extended, "_compiled"))
        self.assertEqual([m.group(0) for m in re.finditer(pattern,text,re.I)],
                         [m.group(0) for m in extended._compiled(pattern).finditer(text)])


if __name__ == "__main__":
    unittest.main()
