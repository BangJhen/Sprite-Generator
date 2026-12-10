import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from sprite_generator.extraction import ExtractionError, extract_character, save_extraction


class ExtractCharacterTests(unittest.TestCase):
    def test_preserves_existing_alpha_and_crops_to_visible_character(self):
        image = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
        for y in range(2, 6):
            for x in range(3, 5):
                image.putpixel((x, y), (220, 30, 40, 200))

        result = extract_character(image, method="auto", padding=1)

        self.assertEqual(result.method, "alpha")
        self.assertEqual(result.bbox, (3, 2, 5, 6))
        self.assertEqual(result.crop_box, (2, 1, 6, 7))
        self.assertEqual(result.cutout.getpixel((3, 2)), (220, 30, 40, 200))
        self.assertEqual(result.mask.getpixel((3, 2)), 200)
        self.assertEqual(result.cropped.size, (4, 6))

    def test_removes_border_connected_flat_background(self):
        image = Image.new("RGB", (9, 9), (255, 255, 255))
        for y in range(2, 7):
            for x in range(3, 6):
                image.putpixel((x, y), (200, 20, 20))

        result = extract_character(image, method="auto", padding=0)

        self.assertEqual(result.method, "flat")
        self.assertEqual(result.bbox, (3, 2, 6, 7))
        self.assertEqual(result.mask.getpixel((0, 0)), 0)
        self.assertEqual(result.mask.getpixel((4, 4)), 255)
        self.assertEqual(result.cropped.size, (3, 5))

    def test_rejects_nonuniform_border_in_flat_mode(self):
        image = Image.new("RGB", (8, 8), "white")
        for x in range(8):
            image.putpixel((x, 0), (x * 30, 0, 0))

        with self.assertRaisesRegex(ExtractionError, "background"):
            extract_character(image, method="flat")

    def test_writes_cutout_mask_and_metadata(self):
        image = Image.new("RGB", (9, 9), "white")
        for y in range(2, 7):
            for x in range(3, 6):
                image.putpixel((x, y), (200, 20, 20))
        result = extract_character(image, method="flat", padding=1)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            save_extraction(result, output, source_name="example.png")
            metadata = json.loads((output / "extraction.json").read_text())
            with Image.open(output / "character.png") as cutout, Image.open(output / "mask.png") as mask:
                self.assertEqual(cutout.mode, "RGBA")
                self.assertEqual(cutout.size, (5, 7))
                self.assertEqual(mask.mode, "L")
                self.assertEqual(mask.size, (9, 9))
            self.assertEqual(metadata["bbox_xyxy"], [3, 2, 6, 7])
            self.assertEqual(metadata["source"], "example.png")


if __name__ == "__main__":
    unittest.main()
