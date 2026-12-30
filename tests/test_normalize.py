"""离线检查最小改动的定位与 Word 修订，不依赖样稿或第三方包。"""
import pathlib
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.docx_engine.reader import Doc, W, q  # noqa: E402
from app.docx_engine.writer import export_docx  # noqa: E402
from app.review.pipeline import Reviewer  # noqa: E402


class NormalizeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name)
        source = self.root / "input.docx"
        with zipfile.ZipFile(source, "w") as zf:
            zf.writestr("word/document.xml", (
                f'<w:document xmlns:w="{W}"><w:body><w:p><w:r>'
                '<w:t>示例：多余的字。</w:t></w:r></w:p></w:body></w:document>'
            ))
        self.doc = Doc(source)
        self.reviewer = Reviewer({}, "second", "standard")

    def normalize(self, after):
        raw = {"para_id": "P001", "quote": "多余的字", "action": "replace", "after": after}
        finding, = self.reviewer._normalize(self.doc, [raw])
        return finding

    def test_shrunk_deletion_exports_only_the_removed_character(self):
        finding = self.normalize("多余字")
        self.assertEqual(finding["action"], "delete")
        self.assertEqual((finding["start"], finding["end"], finding["quote"]), (5, 6, "的"))
        output = self.root / "output.docx"
        export_docx(self.doc, [finding], output)
        with zipfile.ZipFile(output) as zf:
            root = ET.fromstring(zf.read("word/document.xml"))
        self.assertEqual([el.text for el in root.iter(q("delText"))], ["的"])
        self.assertEqual("".join(el.text for el in root.iter(q("t"))), "示例：多余字。")
        self.assertIsNone(root.find(".//" + q("ins")))

    def test_shrunk_replacement_and_missing_suggestion(self):
        finding = self.normalize("多余的词")
        self.assertEqual((finding["action"], finding["quote"], finding["after"]), ("replace", "字", "词"))
        self.assertEqual(self.normalize("")["action"], "comment_only")


if __name__ == "__main__":
    unittest.main()
