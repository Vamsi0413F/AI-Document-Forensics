import io
import tempfile
import unittest
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw

from member2.fingerprint import generate_sha256
from member2.metadata import extract_metadata
from member2.formatting import analyze_formatting
from member2.visual import analyze_visual_elements


class TestMember2Forensics(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        tmp = Path(cls._tmpdir.name)
        cls.AUTHENTIC_PDF = tmp / "authentic.pdf"
        cls.MODIFIED_PDF = tmp / "modified.pdf"
        cls.IMAGE_PDF = tmp / "image_sample.pdf"

        # 1. Authentic uniform PDF with metadata
        doc1 = pymupdf.open()
        p1 = doc1.new_page()
        for idx, line in enumerate([
            "Title Header", "Subtitle", "Section One", "Issued To: Alice",
            "Line A", "Line B", "Line C", "Line D", "Line E"
        ]):
            p1.insert_text((72, 72 + idx * 24), line, fontsize=11, fontname="helv")
        doc1.set_metadata({"title": "Authentic", "author": "Registrar"})
        doc1.save(cls.AUTHENTIC_PDF)
        doc1.close()

        # 2. Modified PDF with an injected line in a different font/size
        doc2 = pymupdf.open()
        p2 = doc2.new_page()
        lines = [
            ("Title Header", "helv", 11),
            ("Subtitle", "helv", 11),
            ("Section One", "helv", 11),
            ("Issued To: Bob", "helv", 11),
            ("Normal line 1", "helv", 11),
            ("Normal line 2", "helv", 11),
            ("Injected value", "cour", 15),
            ("Normal line 3", "helv", 11),
            ("Normal line 4", "helv", 11),
        ]
        for idx, (text, font, size) in enumerate(lines):
            p2.insert_text((72, 72 + idx * 24), text, fontsize=size, fontname=font)
        doc2.save(cls.MODIFIED_PDF)
        doc2.close()

        # 3. PDF with an embedded image
        doc3 = pymupdf.open()
        p3 = doc3.new_page()
        p3.insert_text((72, 72), "Document with embedded seal", fontsize=12, fontname="helv")
        img = Image.new("RGB", (100, 100), color=(200, 30, 30))
        ImageDraw.Draw(img).rectangle([10, 10, 90, 90], outline=(255, 255, 255), width=3)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        p3.insert_image(pymupdf.Rect(72, 120, 172, 220), stream=buf.getvalue())
        doc3.save(cls.IMAGE_PDF)
        doc3.close()

    @classmethod
    def tearDownClass(cls):
        cls._tmpdir.cleanup()

    def test_fingerprint(self):
        """Different documents should produce different fingerprints."""

        authentic_hash = generate_sha256(self.AUTHENTIC_PDF)
        modified_hash = generate_sha256(self.MODIFIED_PDF)

        self.assertEqual(len(authentic_hash), 64)
        self.assertEqual(len(modified_hash), 64)
        self.assertNotEqual(authentic_hash, modified_hash)

    def test_metadata(self):
        """Metadata extraction should return document information."""

        result = extract_metadata(self.AUTHENTIC_PDF)

        self.assertIn("page_count", result)
        self.assertIn("has_metadata", result)
        self.assertEqual(result["page_count"], 1)

    def test_formatting(self):
        """Formatting analysis should detect unusual formatting."""

        result = analyze_formatting(self.MODIFIED_PDF)

        self.assertIn("fonts", result)
        self.assertIn("font_sizes", result)
        self.assertIn("text_blocks", result)
        self.assertIn("anomalies", result)

        self.assertGreater(len(result["anomalies"]), 0)

    def test_visual_elements(self):
        """Visual analysis should detect embedded images."""

        result = analyze_visual_elements(self.IMAGE_PDF)

        self.assertIn("image_count", result)
        self.assertIn("images", result)

        self.assertGreater(result["image_count"], 0)


if __name__ == "__main__":
    unittest.main()