"""Generate inline previews for PDF figures in Quarto's rendered pages."""
import os
import re
import shutil
import struct
import subprocess
from pathlib import Path
from urllib.parse import unquote


def render_pdf_figures(output):
    """Browsers cannot display a PDF directly in an image element."""
    gs = shutil.which("gs") or shutil.which("gswin64c")

    def preview(match):
        url = match["url"]
        pdf = (page.parent / unquote(url)).resolve()
        if not pdf.is_relative_to(output) or not pdf.is_file():
            return match[0]
        if not gs:
            return f'<a href="{url}">View figure (PDF)</a>'

        png = pdf.with_suffix(".pdf.png")
        subprocess.run([
            gs, "-q", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-dLastPage=1",
            "-sDEVICE=pngalpha", "-r144", "-o", str(png), str(pdf)
        ], check=True)
        # Reserve the correct space before the full-resolution image arrives.
        with png.open("rb") as image:
            image.seek(16)
            width, height = struct.unpack(">II", image.read(8))
        tag = match[0].replace(f'src="{url}"', f'src="{url}.png"')
        size = re.search(r' width="(\d+)"', tag)
        if size:
            tag = tag.replace(size[0], f'{size[0]} height="{round(int(size[1]) * height / width)}"')
        else:
            tag = tag.replace("<img ", f'<img width="{width // 2}" height="{height // 2}" ')
        return tag

    for page in (output / "posts").rglob("*.html"):
        html = page.read_text(encoding="utf-8")
        updated = re.sub(r'<img [^>]*?src="(?P<url>[^"]+\.pdf)"[^>]*>', preview, html)
        if updated != html:
            page.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    render_pdf_figures(Path(os.environ["QUARTO_PROJECT_OUTPUT_DIR"]).resolve())
