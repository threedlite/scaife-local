"""The `sheets` output (PDF-EXPORT-PLAN.md §4.1): from the pages PDF, one landscape sheet per
spread for duplex printing at home. Page 1, the title page, stands alone on the right half
of the first sheet; then pages 2 and 3 side by side, 4 and 5, and so on; a last sheet with
no recto keeps its right half blank. Nothing is typeset again: pypdf places the pages."""
from pypdf import PdfReader, PdfWriter, Transformation


def sheet_pairs(n):
    """Indices (0-based) of the (left, right) pages of each sheet for n pages."""
    pairs = [(None, 0)]
    for i in range(1, n, 2):
        pairs.append((i, i + 1 if i + 1 < n else None))
    return pairs


def sheets(src, dst):
    reader = PdfReader(src)
    writer = PdfWriter()
    n = len(reader.pages)
    if n == 0:
        raise ValueError("empty PDF")
    pw, ph = float(reader.pages[0].mediabox.width), float(reader.pages[0].mediabox.height)
    for left, right in sheet_pairs(n):
        sheet = writer.add_blank_page(width=2 * pw, height=ph)
        if left is not None:
            sheet.merge_transformed_page(reader.pages[left], Transformation().translate(0, 0))
        if right is not None:
            sheet.merge_transformed_page(reader.pages[right], Transformation().translate(pw, 0))
    if reader.metadata:
        writer.add_metadata({k: v for k, v in reader.metadata.items() if isinstance(v, str)})
    with open(dst, "wb") as f:
        writer.write(f)
    return len(writer.pages)
