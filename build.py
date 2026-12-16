"""Build the Pages site using only the notes listed in publish.toml (Python 3.11+)."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import tomllib
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
MEDIA = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".avif", ".pdf"}
WATCH_TEXT_SUFFIXES = {".cjs", ".css", ".html", ".js", ".md", ".py", ".qmd", ".toml", ".yaml", ".yml"}
WATCH_INTERVAL_SECONDS = 1


class LinkedMedia(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = set()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if not value or (tag, key) not in {("img", "src"), ("a", "href")}:
                continue
            url = urlsplit(value)
            path = Path(unquote(url.path))
            if not url.scheme and not url.netloc and path.suffix.lower() in MEDIA:
                self.files.add(path)


def find_quarto():
    installed = shutil.which("quarto")
    if installed:
        return installed
    portable = Path(os.environ.get("LOCALAPPDATA", ".")) / "Programs/QuartoBlogCLI/bin/quarto.exe"
    if portable.is_file():
        return str(portable)
    raise SystemExit("Install Quarto and add its bin directory to PATH.")


def find_node():
    installed = shutil.which("node")
    if installed:
        return installed

    candidates = []
    if conda_prefix := os.environ.get("CONDA_PREFIX"):
        prefix = Path(conda_prefix)
        if os.name == "nt":
            candidates.extend((prefix / "node.exe", prefix / "Library/bin/node.exe"))
        else:
            candidates.append(prefix / "bin/node")

    if os.name == "nt":
        if nvm_symlink := os.environ.get("NVM_SYMLINK"):
            candidates.append(Path(nvm_symlink) / "node.exe")
        if program_files := os.environ.get("ProgramFiles"):
            candidates.append(Path(program_files) / "nodejs/node.exe")
        if local_app_data := os.environ.get("LOCALAPPDATA"):
            candidates.append(Path(local_app_data) / "Programs/nodejs/node.exe")

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    raise SystemExit("Install Node.js 22 and add it to PATH, then rerun the build.")


def rename_directory(source, destination):
    for attempt in range(5):
        try:
            source.rename(destination)
            return
        except PermissionError:
            if os.name != "nt" or attempt == 4:
                raise
            time.sleep(0.1 * (attempt + 1))


def prepare_note(source, post, order):
    text = source.read_text(encoding="utf-8-sig")
    match = re.match(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n", text, re.S)
    meta, body = (match[1], text[match.end():]) if match else ("", text)
    # The editor exports a leading title and [toc]. Quarto supplies both.
    heading = re.match(r"\s*# ([^\n]+)\n", body)
    if heading:
        body = body[heading.end():]
    if not re.search(r"^title:", meta, re.M):
        title = heading[1] if heading else source.stem
        meta += "\ntitle: " + json.dumps(title)
    body = re.sub(r"\A\s*\[toc\][ \t]*\n", "", body, flags=re.I)
    body = normalise_markdown(body, post.get("anchors", {}))
    # Preserve the precision of year-only dates when showing post metadata.
    meta = re.sub(r"""^date:\s*["']?(\d{4})["']?\s*$""",
                  r'date: "\1-01-01"', meta, flags=re.M)
    if post.get("description"):
        meta += "\ndescription: " + json.dumps(post["description"], ensure_ascii=False)
    if not re.search(r"^categories:", meta, re.M):
        meta += "\ncategories: " + json.dumps([source.parent.name.replace("_", " ")])
    return f"---\n{meta.strip()}\npublication-order: {order}\n---\n\n{body.lstrip()}"


def normalise_markdown(body, anchors):
    """Keep display equations intact and leave fenced examples verbatim."""
    lines = []
    fence = None
    in_math = False
    for line in body.splitlines(keepends=True):
        token = line.lstrip(" >\t").strip()
        marker = re.match(r"^(~{3,}|\x60{3,})", token)
        if fence:
            if token.startswith(fence) and not token.strip(fence[0]):
                fence = None
        elif marker and not in_math:
            fence = marker[1]
        elif token == "$$":
            in_math = not in_math
        elif in_math and not token:
            continue
        elif not in_math:
            for old, new in anchors.items():
                line = line.replace(f"](#{old})", f"](#{new})")
        lines.append(line)
    return "".join(lines)


def build(notes, quarto, node, work):
    site = work / "site"
    shutil.copytree(ROOT / "site", site)
    manifest = tomllib.loads((ROOT / "publish.toml").read_text(encoding="utf-8"))
    posts = manifest.get("post", [])
    seen = set()
    for order, post in enumerate(posts, 1):
        relative = Path(post["source"])
        source = (notes / relative).resolve()
        if relative.is_absolute() or ".." in relative.parts or not source.is_relative_to(notes):
            raise ValueError(f"Expected a relative note path: {relative}")
        if source.suffix.lower() != ".md" or not source.is_file() or source in seen:
            raise ValueError(f"Missing, duplicate, or non-Markdown post: {relative}")
        seen.add(source)
        target = (site / "posts" / relative).with_suffix(".qmd")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(prepare_note(source, post, order), encoding="utf-8")
        # Let Pandoc resolve Markdown references, raw HTML and filenames with spaces.
        html = subprocess.check_output(
            [quarto, "pandoc", str(target), "-f", "markdown", "-t", "html5", "--mathjax"],
            encoding="utf-8",
        )
        media = LinkedMedia()
        media.feed(html)
        for link in media.files:
            src = (source.parent / link).resolve()
            dst = (target.parent / link).resolve()
            if link.is_absolute() or not src.is_relative_to(notes) or not dst.is_relative_to(site / "posts"):
                raise ValueError(f"Asset outside the notes tree in {relative}: {link}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)

    subprocess.run([quarto, "render"], cwd=site, check=True)
    output = site / "_site"
    env = os.environ.copy()
    if "CONDA_PREFIX" in env:
        modules = Path(env["CONDA_PREFIX"]) / "blog-math" / "node_modules"
        if modules.is_dir():
            env["NODE_PATH"] = str(modules)
    subprocess.run([node, str(ROOT / "render-math.cjs"), str(output)], env=env, check=True)
    (output / ".nojekyll").touch()
    (output / ".blog-build").write_text("Generated by build.py\n", encoding="utf-8")
    destination = ROOT / "docs"
    previous = work / "previous"
    if destination.exists():
        if not (destination / ".blog-build").is_file():
            raise ValueError("docs/ already exists and is not a generated blog build.")
        rename_directory(destination, previous)
    try:
        rename_directory(output, destination)
    except OSError:
        if previous.exists():
            rename_directory(previous, destination)
        raise
    timestamp = datetime.now().strftime("%Y-%m-%d, %H:%M")
    print(f"[{timestamp}] Built {len(posts)} posts in {destination}")


def watched_files(notes):
    yield ROOT / "build.py"
    yield ROOT / "render-math.cjs"
    yield ROOT / "publish.toml"
    for root in (ROOT / "site", notes):
        for path in root.rglob("*"):
            relative = path.relative_to(root)
            if path.is_file() and ".git" not in relative.parts:
                yield path


def watch_snapshot(notes):
    snapshot = {}
    for path in watched_files(notes):
        try:
            stat = path.stat()
            content = None
            if path.suffix.lower() in WATCH_TEXT_SUFFIXES:
                content = hashlib.blake2b(path.read_bytes(), digest_size=16).digest()
        except FileNotFoundError:
            continue
        snapshot[path] = (stat.st_mtime_ns, stat.st_size, content)
    return snapshot


def build_once(notes, quarto, node):
    with tempfile.TemporaryDirectory(prefix=".blog-build-", dir=ROOT) as temp:
        build(notes, quarto, node, Path(temp))


def watch(notes, quarto, node):
    print("Watching site files, publish.toml, and notes for changes; press Ctrl+C to stop.")
    previous = watch_snapshot(notes)
    try:
        build_once(notes, quarto, node)
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        print(f"Build failed: {error}", flush=True)
    while True:
        try:
            time.sleep(WATCH_INTERVAL_SECONDS)
            current = watch_snapshot(notes)
            if current == previous:
                continue
            previous = current
            time.sleep(WATCH_INTERVAL_SECONDS)
            if watch_snapshot(notes) != current:
                continue
            print("Change detected; rebuilding...")
            build_once(notes, quarto, node)
        except (OSError, subprocess.CalledProcessError, ValueError) as error:
            print(f"Build failed: {error}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notes", required=True, type=Path, help="Local notes checkout")
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Rebuild when blog or notes source files change",
    )
    args = parser.parse_args()
    notes = args.notes.resolve()
    if not notes.is_dir():
        parser.error(f"--notes directory does not exist or is not a directory: {notes}")
    quarto = find_quarto()
    node = find_node()
    try:
        watch(notes, quarto, node) if args.watch else build_once(notes, quarto, node)
    except KeyboardInterrupt:
        print("\nStopped watching.")
