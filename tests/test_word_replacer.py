"""Unit tests for Word Document Image Replacer Engine."""

import io
import shutil
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest
from PIL import Image

from core.word_replacer import (
    WordReplacer,
    get_folder_images,
    natural_sort_key,
)


def _create_minimal_docx(
    file_path: Path, image_count: int = 3
) -> list[str]:
    """Helper to create a valid minimal .docx file with given number of images."""
    rids = []
    # Create sample red 100x100 png bytes
    dummy_img = Image.new("RGB", (100, 100), color="red")
    img_buf = io.BytesIO()
    dummy_img.save(img_buf, format="PNG")
    img_bytes = img_buf.getvalue()

    with zipfile.ZipFile(file_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # [Content_Types].xml
        zf.writestr(
            "[Content_Types].xml",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="png" ContentType="image/png"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>""",
        )

        # _rels/.rels
        zf.writestr(
            "_rels/.rels",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>""",
        )

        # word/_rels/document.xml.rels
        rels_xml = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
        ]
        for i in range(image_count):
            rid = f"rId{i + 10}"
            rids.append(rid)
            rels_xml.append(
                f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/dummy_{i + 1}.png"/>'
            )
            zf.writestr(f"word/media/dummy_{i + 1}.png", img_bytes)
        rels_xml.append("</Relationships>")
        zf.writestr("word/_rels/document.xml.rels", "\n".join(rels_xml))

        # word/document.xml
        doc_xml = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"',
            '            xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"',
            '            xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"',
            '            xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"',
            '            xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">',
            "  <w:body>",
        ]
        for i, rid in enumerate(rids):
            doc_xml.append(f"    <w:p><w:r><w:t>Step {i + 1}</w:t></w:r></w:p>")
            doc_xml.append(
                f"""    <w:p><w:r>
      <w:drawing>
        <wp:inline>
          <wp:extent cx="4000000" cy="2000000"/>
          <a:graphic>
            <a:graphicData>
              <pic:pic>
                <pic:blipFill>
                  <a:blip r:embed="{rid}"/>
                </pic:blipFill>
                <pic:spPr>
                  <a:xfrm>
                    <a:ext cx="4000000" cy="2000000"/>
                  </a:xfrm>
                </pic:spPr>
              </pic:pic>
            </a:graphicData>
          </a:graphic>
        </wp:inline>
      </w:drawing>
    </w:r></w:p>"""
            )
        doc_xml.append("  </w:body>")
        doc_xml.append("</w:document>")
        zf.writestr("word/document.xml", "\n".join(doc_xml))

    return rids


def test_natural_sort_key_handles_missing_steps():
    """Verify natural sorting handles missing steps and numbers correctly."""
    filenames = [
        "Step_10.png",
        "Step_1.png",
        "Step_4.png",  # Step 3 was deleted
        "Step_2.png",
    ]
    sorted_files = sorted(filenames, key=natural_sort_key)
    assert sorted_files == [
        "Step_1.png",
        "Step_2.png",
        "Step_4.png",
        "Step_10.png",
    ]


def test_count_doc_images():
    """Verify image count from .docx file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        doc_path = Path(tmpdir) / "test.docx"
        _create_minimal_docx(doc_path, image_count=3)

        count = WordReplacer.count_doc_images(doc_path)
        assert count == 3


def test_replace_images_with_missing_steps():
    """Verify replacing images in Word file even when steps are missing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        doc_path = tmp_path / "lab_report.docx"
        _create_minimal_docx(doc_path, image_count=3)

        # Create images with missing step: Step_1, Step_2, Step_4 (Step_3 deleted!)
        folder = tmp_path / "screenshots"
        folder.mkdir()

        # Step 1: 200x100 blue
        img1 = Image.new("RGB", (200, 100), color="blue")
        img1.save(folder / "Step_1.png")

        # Step 2: 300x150 green
        img2 = Image.new("RGB", (300, 150), color="green")
        img2.save(folder / "Step_2.png")

        # Step 4: 400x200 yellow (Step 3 intentionally missing!)
        img4 = Image.new("RGB", (400, 200), color="yellow")
        img4.save(folder / "Step_4.png")

        # Get folder images
        folder_images = get_folder_images(folder)
        assert [p.name for p in folder_images] == [
            "Step_1.png",
            "Step_2.png",
            "Step_4.png",
        ]

        # Perform replacement
        out_path = tmp_path / "lab_report_final.docx"
        result = WordReplacer.replace_images(
            docx_path=doc_path,
            image_paths=folder_images,
            output_path=out_path,
            preserve_aspect_ratio=True,
        )

        assert result.success is True
        assert result.total_doc_images == 3
        assert result.replaced_count == 3
        assert result.output_path == out_path
        assert out_path.exists()

        # Verify output docx contains the new media files
        with zipfile.ZipFile(out_path, "r") as zf:
            namelist = zf.namelist()
            assert any("replaced_1_Step_1" in name for name in namelist)
            assert any("replaced_2_Step_2" in name for name in namelist)
            assert any("replaced_3_Step_4" in name for name in namelist)

            # Check that document.xml points to the new rids
            doc_xml = zf.read("word/document.xml").decode("utf-8")
            assert "rIdRepl1" in doc_xml
            assert "rIdRepl2" in doc_xml
            assert "rIdRepl3" in doc_xml


def test_replace_images_partial_count():
    """Verify handling when folder has fewer images than Word document."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        doc_path = tmp_path / "report.docx"
        _create_minimal_docx(doc_path, image_count=4)

        # Folder has only 2 images
        folder = tmp_path / "screens"
        folder.mkdir()
        Image.new("RGB", (100, 100), color="cyan").save(folder / "Step_1.png")
        Image.new("RGB", (100, 100), color="magenta").save(folder / "Step_2.png")

        folder_images = get_folder_images(folder)
        result = WordReplacer.replace_images(
            docx_path=doc_path,
            image_paths=folder_images,
        )

        assert result.success is True
        assert result.total_doc_images == 4
        assert result.replaced_count == 2
        assert "2 image(s) in Word remained untouched" in result.message


def test_replace_images_custom_reordered():
    """Verify that reordering the input picture list changes the document assignment order."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        doc_path = tmp_path / "manual.docx"
        _create_minimal_docx(doc_path, image_count=3)

        folder = tmp_path / "screens"
        folder.mkdir()
        img1 = folder / "Step_1.png"
        img2 = folder / "Step_2.png"
        img4 = folder / "Step_4.png"

        Image.new("RGB", (100, 100), color="blue").save(img1)
        Image.new("RGB", (100, 100), color="green").save(img2)
        Image.new("RGB", (100, 100), color="yellow").save(img4)

        # User dragged/reordered them: Step_4 first, then Step_1, then Step_2
        reordered = [img4, img1, img2]

        out_path = tmp_path / "manual_reordered.docx"
        result = WordReplacer.replace_images(
            docx_path=doc_path,
            image_paths=reordered,
            output_path=out_path,
        )

        assert result.success is True
        assert result.replaced_count == 3
        # Check details confirm Step_4 was assigned to Doc Image #1
        assert "Doc Image #1 ➔ 'Step_4.png'" in result.details[0]
        assert "Doc Image #2 ➔ 'Step_1.png'" in result.details[1]
        assert "Doc Image #3 ➔ 'Step_2.png'" in result.details[2]
