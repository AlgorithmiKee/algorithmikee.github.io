# Ke Zhang’s technical notes

A Quarto blog built from selected Markdown files in a separate notes checkout.

## Select articles

Edit `publish.toml`. Each `[[post]]` entry contains a source path relative to the notes checkout and an optional description. Entries appear on the homepage in file order. Remove an entry and rebuild to take its page off the site. Keep editing the original Markdown and figures in the notes checkout.

Use relative Markdown links between notes, such as `[decision theory](bayes-decision-theory.md#binary-classification)`. The build links to the HTML page when the target is in `publish.toml` and preserves the section fragment. Links to unpublished notes stay unchanged until you add those notes and rebuild.

## Build and preview

### Prerequisites

Install [Quarto](https://quarto.org/docs/get-started/), Python 3.11 or later, and Node.js 22 with npm. On Windows, install Node.js 22 from PowerShell:

```powershell
winget install --id OpenJS.NodeJS.22 --exact
```

Close and reopen PowerShell after installation, then verify the executables:

```powershell
node --version
npm --version
```

If this is an integrated terminal in VS Code and it still cannot find Node.js, fully close and reopen VS Code; existing integrated terminals inherit the environment captured when VS Code started. To refresh only the current terminal, run:

```powershell
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
    [Environment]::GetEnvironmentVariable("Path", "User")
```

From the repository root, install the Node.js dependencies:

```text
npm ci --ignore-scripts
```

Run that command again whenever `package-lock.json` changes. Codespaces and GitHub Actions install these dependencies automatically. To preview embedded PDF figures inline, optionally install Ghostscript and put `gs` or `gswin64c` on `PATH`. Without it, the local preview links to the original PDFs.

### Conda setup on macOS or Linux

To keep npm dependencies inside the `github-pages` Conda environment, use the following setup in place of the repository-local npm install:

```bash
conda activate github-pages
conda install nodejs=22
mkdir -p "$CONDA_PREFIX/blog-math"
cp package.json package-lock.json "$CONDA_PREFIX/blog-math/"
npm ci --prefix "$CONDA_PREFIX/blog-math" --ignore-scripts
python build.py --notes ../notes
```

### Math rendering

After Quarto builds the pages and search index, `build.py` runs `render-math.cjs`. MathJax generates HTML and assistive MathML for each expression and saves a shared stylesheet and fonts under `docs/site_libs/mathjax/`. Article equations work with JavaScript disabled. Search results load MathJax from jsDelivr on demand.

Keep writing TeX in the notes. Add shared macros in `render-math.cjs`. A TeX error reports the generated HTML file, line and expression and stops the build before replacing `docs/`.

### GitHub Codespaces

Rebuild or create a Codespace for this repository. Its setup installs Quarto 1.11.9, checks out `AlgorithmiKee/notes` as `/workspaces/notes`, and performs an initial build. To rebuild and preview later, run these Bash commands from this repository:

```bash
python3 build.py --notes /workspaces/notes
python3 -m http.server 8427 --bind 0.0.0.0 --directory docs
```

VS Code forwards port 8427; open the forwarded address from the **Ports** view. If the preview server is already running, run only the build command and refresh the browser.

### Windows PowerShell

Run the following from this repository in PowerShell:

```powershell
python build.py --notes "$env:USERPROFILE/Desktop/notes"
python -m http.server 8427 --bind 127.0.0.1 --directory docs
```

Open [the local preview](http://127.0.0.1:8427/). If the preview server is already running, run only the build command and refresh the browser. The build reads the current working files in the chosen notes checkout, including local edits. It stages the selected posts and linked figures in a temporary directory, then replaces `docs/` after Quarto renders successfully.

To rebuild automatically after changes to `site/`, `publish.toml`, or files in the notes checkout, add `--watch`:

```powershell
python build.py --notes "$env:USERPROFILE/Desktop/notes" --watch
```

The watcher performs an initial build and then rebuilds each time watched files stop changing. Keep the local preview server running in a second terminal and refresh the page after a successful rebuild. Press Ctrl+C to stop the watcher.

## Customize the layout

Edit `site/_quarto.yml` for the theme, navigation, or article layout. Edit `site/index.qmd` for the homepage and `site/styles.css` for typography and spacing. Run the build again, or use `--watch`, to preview your changes.

## Automatic publishing

A push to `AlgorithmiKee/notes` on `main` requests a build here. A push to this repository’s `main` also starts a build, so changing the theme or `publish.toml` updates the site. Every build checks out both current branches, renders the selected articles and their linked media, and deploys the generated site through GitHub Pages. A failed render leaves the previous deployment live. The local `docs/` directory is ignored by Git.

### Enable once

1. In the [blog’s Pages settings](https://github.com/AlgorithmiKee/algorithmikee.github.io/settings/pages), set **Build and deployment → Source** to **GitHub Actions**. Push the blog source, including `.github/workflows/publish.yml`, to the blog’s `main` branch. This push starts the first deployment.
2. Create a [fine-grained personal access token](https://github.com/settings/personal-access-tokens/new) for the **AlgorithmiKee** resource owner. Under **Only select repositories**, select **algorithmikee.github.io**. Grant the **Actions** repository permission **Read and write**. Save the token in the [notes repository’s Actions secrets](https://github.com/AlgorithmiKee/notes/settings/secrets/actions) as `BLOG_DISPATCH_TOKEN`. Renew this secret when the token expires.
3. Merge the notes repository’s `.github/workflows/notify-blog.yml` from `add-on` into `main`. That push exercises the cross-repository trigger. Follow **Notify blog** in the [notes Actions tab](https://github.com/AlgorithmiKee/notes/actions), then **Publish blog** in the [blog Actions tab](https://github.com/AlgorithmiKee/algorithmikee.github.io/actions).

### Everyday use

Edit a note or figure and push it to `notes/main`, directly or through a merge. Local edits and work on `add-on` can still be previewed with the local build command above. Each push to `notes/main` triggers a build, including edits to drafts. Only entries in `publish.toml` become articles. To retire or rename a selected source, update its manifest entry as well.

For an immediate rebuild or a retry, open **Publish blog → Run workflow** in the blog’s Actions tab and choose `main`. To diagnose a failed update, check **Notify blog** for dispatch or token errors and **Publish blog** for render or deployment errors.
