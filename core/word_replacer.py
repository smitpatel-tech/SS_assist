"""Word Document Image Replacer Engine.

Line-wise replacement of images inside a Word (.docx) file using an ordered
sequence of picture files from a folder.

Features:
- Line-wise sequential image discovery in document body.
- Natural alphanumeric sorting (Step_1, Step_2, Step_10) so missing steps
  (e.g. Step_3 deleted by mistake) are handled seamlessly without breaking sequence.
- Independent relationship mapping: each replaced image gets its own unique
  relationship ID and media entry, preventing duplicates or shared-image bugs.
- Aspect ratio preservation: preserves placeholder width while recalculating height.
- Pure Python: uses standard zipfile + xml.etree and Pillow. No MS Word or python-docx required.
"""

from __future__ import annotations

import io
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

from PIL import Image

from core.logger import get_logger

logger = get_logger(__name__)

# Supported image file extensions
SUPPORTED_IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif", ".tiff"}
)

# OpenXML Namespaces
NAMESPACES = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "v": "urn:schemas-microsoft-com:vml",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
    "ct": "http://schemas.openxmlformats.org/package/2006/content-types",
}

# Pre-register namespaces so ElementTree serializes with standard prefixes
for prefix, uri in NAMESPACES.items():
    ET.register_namespace(prefix, uri)

# MIME Content Types for common extensions
EXTENSION_MIME_MAP = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "bmp": "image/bmp",
    "webp": "image/webp",
    "gif": "image/gif",
    "tiff": "image/tiff",
}


def natural_sort_key(item: str | Path) -> list[int | str]:
    """Return a sort key for natural alphanumeric ordering.

    Examples:
        'Step_1.png'  -> ['step_', 1, '.png']
        'Step_2.png'  -> ['step_', 2, '.png']
        'Step_10.png' -> ['step_', 10, '.png']
    """
    name = item.name if isinstance(item, Path) else str(item)
    return [
        int(chunk) if chunk.isdigit() else chunk.lower()
        for chunk in re.split(r"(\d+)", name)
    ]


def get_folder_images(folder_path: Path) -> list[Path]:
    """Scan folder for supported images and return them sorted naturally."""
    if not folder_path or not folder_path.is_dir():
        return []

    images = [
        p
        for p in folder_path.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS
    ]
    images.sort(key=natural_sort_key)
    return images


@dataclass
class DocxImagePlaceholder:
    """Represents a single image found in the document body in line-wise order."""

    index: int
    element_type: str  # 'drawing' or 'pict'
    drawing_elem: ET.Element
    blip_elem: ET.Element
    current_rid: str
    extent_elem: Optional[ET.Element] = None
    xfrm_ext_elem: Optional[ET.Element] = None


@dataclass
class ReplacementResult:
    """Summary of the image replacement operation."""

    success: bool
    output_path: Optional[Path] = None
    total_doc_images: int = 0
    total_input_images: int = 0
    replaced_count: int = 0
    message: str = ""
    details: list[str] = field(default_factory=list)


class WordReplacer:
    """Engine to inspect and replace images in Word (.docx) files line-wise."""

    @staticmethod
    def count_doc_images(docx_path: Path) -> int:
        """Inspect a .docx file and return the number of images in the main body."""
        placeholders = WordReplacer._find_image_placeholders_from_file(docx_path)
        return len(placeholders)

    @staticmethod
    def _find_image_placeholders_from_file(docx_path: Path) -> list[DocxImagePlaceholder]:
        """Extract all image placeholders from document.xml in document order."""
        if not docx_path.exists() or not docx_path.is_file():
            return []

        try:
            with zipfile.ZipFile(docx_path, "r") as zf:
                if "word/document.xml" not in zf.namelist():
                    return []
                xml_content = zf.read("word/document.xml")
        except Exception as exc:
            logger.error("Failed to read document.xml from %s: %s", docx_path, exc)
            return []

        root = ET.fromstring(xml_content)
        return WordReplacer._find_placeholders_in_tree(root)

    @staticmethod
    def _find_placeholders_in_tree(root: ET.Element) -> list[DocxImagePlaceholder]:
        """Traverse XML tree preorder (line-wise) and collect image placeholders."""
        # Focus on document body if available, else root
        body = root.find(f"{{{NAMESPACES['w']}}}body")
        search_root = body if body is not None else root

        placeholders: list[DocxImagePlaceholder] = []
        r_embed = f"{{{NAMESPACES['r']}}}embed"
        r_id = f"{{{NAMESPACES['r']}}}id"

        # Preorder traversal visits elements in strict line-wise appearance order
        for elem in search_root.iter():
            tag = elem.tag

            # Case 1: Standard OpenXML Drawing (<w:drawing>)
            if tag == f"{{{NAMESPACES['w']}}}drawing":
                # Find <a:blip>
                blip = None
                for child in elem.iter():
                    if child.tag == f"{{{NAMESPACES['a']}}}blip":
                        blip = child
                        break

                if blip is not None:
                    rid = blip.get(r_embed) or blip.get("embed") or blip.get(r_id) or ""
                    if rid:
                        extent_elem = None
                        xfrm_ext_elem = None
                        for child in elem.iter():
                            if child.tag == f"{{{NAMESPACES['wp']}}}extent":
                                extent_elem = child
                            elif child.tag == f"{{{NAMESPACES['a']}}}ext":
                                xfrm_ext_elem = child

                        placeholders.append(
                            DocxImagePlaceholder(
                                index=len(placeholders),
                                element_type="drawing",
                                drawing_elem=elem,
                                blip_elem=blip,
                                current_rid=rid,
                                extent_elem=extent_elem,
                                xfrm_ext_elem=xfrm_ext_elem,
                            )
                        )

            # Case 2: Legacy VML Picture (<w:pict>)
            elif tag == f"{{{NAMESPACES['w']}}}pict":
                imagedata = None
                for child in elem.iter():
                    if child.tag == f"{{{NAMESPACES['v']}}}imagedata":
                        imagedata = child
                        break

                if imagedata is not None:
                    rid = imagedata.get(r_id) or imagedata.get("id") or imagedata.get(r_embed) or ""
                    if rid:
                        placeholders.append(
                            DocxImagePlaceholder(
                                index=len(placeholders),
                                element_type="pict",
                                drawing_elem=elem,
                                blip_elem=imagedata,
                                current_rid=rid,
                            )
                        )

        return placeholders

    @staticmethod
    def replace_images(
        docx_path: Path,
        image_paths: list[Path],
        output_path: Optional[Path] = None,
        preserve_aspect_ratio: bool = True,
        overwrite_with_backup: bool = False,
    ) -> ReplacementResult:
        """Replace images in docx_path line-wise using the sequence in image_paths.

        Args:
            docx_path: Path to target .docx file.
            image_paths: Ordered list of replacement image paths (can be reordered,
                         missing steps are seamlessly supported).
            output_path: Optional path for output file. If None and not overwriting,
                         appends '_updated.docx'.
            preserve_aspect_ratio: If True, keeps placeholder width and adjusts height.
            overwrite_with_backup: If True, creates a .bak copy and overwrites docx_path.

        Returns:
            ReplacementResult with status, count, and details.
        """
        if not docx_path.exists():
            return ReplacementResult(
                success=False,
                message=f"Word document not found: {docx_path}",
            )

        if not image_paths:
            return ReplacementResult(
                success=False,
                message="No images provided for replacement.",
            )

        # Read the existing docx ZIP entries into memory
        try:
            with zipfile.ZipFile(docx_path, "r") as zf:
                archive_files = {name: zf.read(name) for name in zf.namelist()}
        except Exception as exc:
            logger.error("Failed to read docx archive: %s", exc)
            return ReplacementResult(
                success=False,
                message=f"Failed to open Word file: {exc}",
            )

        if "word/document.xml" not in archive_files:
            return ReplacementResult(
                success=False,
                message="Invalid .docx: missing word/document.xml",
            )

        # Parse document.xml
        try:
            doc_root = ET.fromstring(archive_files["word/document.xml"])
        except Exception as exc:
            return ReplacementResult(
                success=False,
                message=f"Failed to parse word/document.xml: {exc}",
            )

        placeholders = WordReplacer._find_placeholders_in_tree(doc_root)
        total_doc_images = len(placeholders)

        if total_doc_images == 0:
            return ReplacementResult(
                success=False,
                total_doc_images=0,
                total_input_images=len(image_paths),
                message="No image placeholders found in the Word document.",
            )

        # Parse word/_rels/document.xml.rels
        rels_path = "word/_rels/document.xml.rels"
        if rels_path in archive_files:
            rels_root = ET.fromstring(archive_files[rels_path])
        else:
            rels_root = ET.Element(
                f"{{{NAMESPACES['rel']}}}Relationships"
            )

        # Parse [Content_Types].xml
        ct_path = "[Content_Types].xml"
        if ct_path in archive_files:
            ct_root = ET.fromstring(archive_files[ct_path])
        else:
            ct_root = ET.Element(f"{{{NAMESPACES['ct']}}}Types")

        # Collect existing relationship IDs to avoid collisions
        existing_rids = set()
        for rel in rels_root.iter(f"{{{NAMESPACES['rel']}}}Relationship"):
            rid = rel.get("Id")
            if rid:
                existing_rids.add(rid)

        # Determine how many images to replace: min(doc_images, input_images)
        replace_count = min(total_doc_images, len(image_paths))
        details: list[str] = []

        r_embed = f"{{{NAMESPACES['r']}}}embed"
        r_id = f"{{{NAMESPACES['r']}}}id"
        rel_type_image = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"

        for i in range(replace_count):
            ph = placeholders[i]
            img_path = image_paths[i]

            # Validate and read the image
            try:
                with Image.open(img_path) as pil_img:
                    img_w, img_h = pil_img.size
                with open(img_path, "rb") as f:
                    img_bytes = f.read()
            except Exception as exc:
                logger.warning("Could not read image %s: %s", img_path, exc)
                details.append(f"Image #{i + 1} skipped: could not load '{img_path.name}' ({exc})")
                continue

            ext = img_path.suffix.lower().lstrip(".")
            if not ext:
                ext = "png"
            content_type = EXTENSION_MIME_MAP.get(ext, f"image/{ext}")

            # Assign unique new relationship ID and media filename
            rid_counter = i + 1
            new_rid = f"rIdRepl{rid_counter}"
            while new_rid in existing_rids:
                rid_counter += 1
                new_rid = f"rIdRepl{rid_counter}"
            existing_rids.add(new_rid)

            new_media_filename = f"replaced_{i + 1}_{img_path.stem}.{ext}"
            new_media_archive_path = f"word/media/{new_media_filename}"

            # Store the replacement image data into the archive
            archive_files[new_media_archive_path] = img_bytes

            # Add new Relationship to document.xml.rels
            new_rel = ET.Element(
                f"{{{NAMESPACES['rel']}}}Relationship",
                {
                    "Id": new_rid,
                    "Type": rel_type_image,
                    "Target": f"media/{new_media_filename}",
                },
            )
            rels_root.append(new_rel)

            # Update the blip / imagedata element in document.xml
            if ph.element_type == "drawing":
                ph.blip_elem.set(r_embed, new_rid)
                # Remove link attribute if it was previously an external link
                r_link = f"{{{NAMESPACES['r']}}}link"
                if r_link in ph.blip_elem.attrib:
                    del ph.blip_elem.attrib[r_link]

                # Adjust dimensions to maintain aspect ratio
                if preserve_aspect_ratio and ph.extent_elem is not None:
                    try:
                        old_cx_str = ph.extent_elem.get("cx")
                        if old_cx_str:
                            old_cx = int(old_cx_str)
                            if old_cx > 0 and img_w > 0:
                                new_cy = int(round(old_cx * (img_h / img_w)))
                                ph.extent_elem.set("cy", str(new_cy))
                                if ph.xfrm_ext_elem is not None:
                                    ph.xfrm_ext_elem.set("cy", str(new_cy))
                    except (ValueError, TypeError) as dim_err:
                        logger.debug("Dimension recalculation skipped: %s", dim_err)

            elif ph.element_type == "pict":
                ph.blip_elem.set(r_id, new_rid)

            # Ensure [Content_Types].xml has an entry for this extension
            has_ext_type = False
            for elem in ct_root.iter(f"{{{NAMESPACES['ct']}}}Default"):
                if elem.get("Extension", "").lower() == ext.lower():
                    has_ext_type = True
                    break
            if not has_ext_type:
                ct_root.append(
                    ET.Element(
                        f"{{{NAMESPACES['ct']}}}Default",
                        {"Extension": ext.lower(), "ContentType": content_type},
                    )
                )

            details.append(
                f"Doc Image #{i + 1} ➔ '{img_path.name}' ({img_w}x{img_h}px)"
            )

        # Serialize modified XMLs back to archive_files
        archive_files["word/document.xml"] = ET.tostring(
            doc_root, encoding="utf-8", xml_declaration=True
        )
        archive_files[rels_path] = ET.tostring(
            rels_root, encoding="utf-8", xml_declaration=True
        )
        archive_files[ct_path] = ET.tostring(
            ct_root, encoding="utf-8", xml_declaration=True
        )

        # Determine target output path
        if overwrite_with_backup:
            backup_path = docx_path.with_suffix(".docx.bak")
            try:
                shutil.copy2(docx_path, backup_path)
                logger.info("Backup created at %s", backup_path)
            except OSError as exc:
                logger.warning("Could not create backup: %s", exc)
            final_output = docx_path
        else:
            if output_path is not None:
                final_output = output_path
            else:
                final_output = docx_path.parent / f"{docx_path.stem}_updated.docx"

        # Write output .docx
        try:
            final_output.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(
                final_output, "w", compression=zipfile.ZIP_DEFLATED
            ) as zf_out:
                for arc_name, data in archive_files.items():
                    zf_out.writestr(arc_name, data)
        except Exception as exc:
            logger.error("Failed to write output docx %s: %s", final_output, exc)
            return ReplacementResult(
                success=False,
                message=f"Failed to write output file: {exc}",
            )

        msg = f"Successfully replaced {replace_count} image(s) in Word document."
        if replace_count < total_doc_images:
            remaining = total_doc_images - replace_count
            msg += f" Note: {remaining} image(s) in Word remained untouched (not enough input pictures)."
        elif replace_count < len(image_paths):
            unused = len(image_paths) - replace_count
            msg += f" Note: {unused} extra picture(s) from folder were not needed."

        logger.info(msg)
        return ReplacementResult(
            success=True,
            output_path=final_output,
            total_doc_images=total_doc_images,
            total_input_images=len(image_paths),
            replaced_count=replace_count,
            message=msg,
            details=details,
        )
