from skilllens.parser import parse_markdown
from support import IsolatedCase


class ParserTests(IsolatedCase):
    def test_bom_crlf_quotes_nested_inline_list(self):
        raw = "\ufeff\r\n---\r\nname: 'It''s fine'\r\ndescription: \"a\\nb\"\r\nmetadata:\r\n  version: '4.0.0'\r\ntags: [writing, 'a,b']\r\n...\r\n正文"
        parsed = parse_markdown(raw, "fallback")
        self.assertTrue(parsed["valid"])
        self.assertEqual(parsed["name"], "It's fine")
        self.assertEqual(parsed["description"], "a\nb")
        self.assertEqual(parsed["tags"], ["writing", "a,b"])
        self.assertEqual(parsed["frontmatter"]["metadata"], {"version": "4.0.0"})
        self.assertEqual(parsed["body_markdown"], "正文")

    def test_blocks_and_dash_list(self):
        for style, expected in [("|", "one\ntwo\n\nthree\n"), (">-", "one two\nthree"),
                                ("|+", "one\ntwo\n\nthree\n\n"), (">+", "one two\nthree\n\n")]:
            with self.subTest(style=style):
                p = parse_markdown(f"---\nname: abc\ndescription: {style}\n  one\n  two\n\n  three\n\ntags:\n  - book\n  - art\n---", "x")
                self.assertEqual(p["description"], expected)
                self.assertEqual(p["tags"], ["book", "art"])

    def test_fallback_and_truncation(self):
        p = parse_markdown("# 标题\n\n" + "文" * 220 + "\n\n次段", "sample")
        self.assertFalse(p["valid"])
        self.assertEqual((p["name"], p["description"]), ("sample", "文" * 200))
        self.assertEqual(len(p["parse_warnings"]), 3)
        self.assertFalse(parse_markdown("---\nname: 无结束", "sample")["valid"])
