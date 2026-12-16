// Typeset Pandoc math after Quarto has built the listings and search index.
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {parse} = require("parse5");
const mathjax = require("mathjax");

const root = path.resolve(process.argv[2]);
const assets = path.join(root, "site_libs", "mathjax");
const tex = {
  packages: {"[+]": ["mathtools"]},
  macros: {
    Epsilon: "\\mathrm{Ε}",
    exist: "\\exists",
    argmax: "\\operatorname*{arg\\,max}",
    argmin: "\\operatorname*{arg\\,min}"
  }
};

function* elements(node) {
  if (node.tagName) yield node;
  for (const child of node.childNodes || []) yield* elements(child);
}

async function renderPage(file, mj) {
  // Start a fresh macro scope per article, keeping one shared font stylesheet.
  mj.startup.input = mj.startup.getInputJax();
  mj.startup.document = mj.startup.getDocument();
  const html = fs.readFileSync(file, "utf8");
  const document = parse(html, {sourceCodeLocationInfo: true});
  const css = path.relative(path.dirname(file), path.join(assets, "math.css")).split(path.sep).join("/");
  let count = 0;
  let offset = 0;
  const chunks = [];
  // Replace only source ranges we own. Preserve Quarto's scripts and markup verbatim.
  function replace(start, end, value) {
    chunks.push(html.slice(offset, start), value);
    offset = end;
  }
  for (const element of elements(document)) {
    const attr = name => element.attrs.find(a => a.name === name)?.value;
    const loc = element.sourceCodeLocation;
    if (element.tagName === "script") {
      const src = attr("src") || "";
      if (src.includes("/polyfill/v3/polyfill.min.js") || src.includes("/npm/mathjax@")) {
        replace(loc.startOffset, loc.endOffset, "");
      }
    }
    if (element.tagName !== "span") continue;
    const classes = attr("class")?.split(/\s+/);
    if (!classes?.includes("math")) continue;
    const display = classes.includes("display");
    const source = element.childNodes[0]?.value;
    try {
      if (element.childNodes.length !== 1 || !source?.startsWith(display ? "\\[" : "\\(")
          || !source.endsWith(display ? "\\]" : "\\)")) {
        throw Error("Unexpected math markup");
      }
      const result = await mj.tex2chtmlPromise(source.slice(2, -2), {display});
      replace(loc.startTag.endOffset, loc.endTag.startOffset, mj.startup.adaptor.outerHTML(result));
      count++;
    } catch (error) {
      throw Error(file + ":" + loc.startLine + ": " + error.message + "\n" + source);
    }
  }
  chunks.push(html.slice(offset));
  const config = {loader: {load: ["[tex]/mathtools"]}, tex, startup: {typeset: false}};
  const search = `<script id="search-math-config" type="application/json" data-version="${mj.version}">${JSON.stringify(config)}</script>`;
  const styles = count ? `<link rel="stylesheet" href="${css}">\n` : "";
  fs.writeFileSync(file, chunks.join("").replace("</head>", () => styles + search + "\n</head>"));
  return count;
}

async function main() {
  const mj = await mathjax.init({
    loader: {
      load: ["input/tex", "output/chtml", "[tex]/mathtools", "a11y/assistive-mml"],
      // Resolve through CommonJS so imports also find packages on Conda's NODE_PATH.
      require: file => import(pathToFileURL(require.resolve(file)).href)
    },
    tex: {
      ...tex,
      packages: {...tex.packages, "[-]": ["noundefined", "noerrors"]},
      formatError(_jax, error) { throw Error(error.message); }
    },
    chtml: {fontURL: "./woff2"}
  });
  let count = 0;
  for (const file of fs.readdirSync(root, {recursive: true})) {
    if (file.endsWith(".html")) count += await renderPage(path.join(root, file), mj);
  }
  const font = path.dirname(require.resolve("@mathjax/mathjax-newcm-font/package.json"));
  fs.cpSync(path.join(font, "chtml", "woff2"), path.join(assets, "woff2"), {recursive: true});
  fs.copyFileSync(require.resolve("mathjax/LICENSE"), path.join(assets, "LICENSE"));
  fs.writeFileSync(path.join(assets, "math.css"), mj.startup.adaptor.textContent(mj.chtmlStylesheet()));
  console.log("Typeset " + count + " expressions with MathJax.");
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
