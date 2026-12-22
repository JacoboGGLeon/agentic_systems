// Run from the repository root with mermaid@11.12.2 and playwright-core@1.56.1
// on NODE_PATH. Set CHROME_PATH to the local Chrome executable.
const fs = require("node:fs");
const crypto = require("node:crypto");
const path = require("node:path");
const { chromium } = require("playwright-core");

async function build() {
  const source = fs.readFileSync("README.md", "utf8").replaceAll("\r\n", "\n");
  const repo = source.match(/raw\.githubusercontent\.com\/JacoboGGLeon\/(\w+)\//)[1];
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH });
  try {
    const page = await browser.newPage({ deviceScaleFactor: 2 });
    await page.route("**/*", route => route.abort());
    await page.addScriptTag({path: path.join(path.dirname(require.resolve("mermaid")), "mermaid.min.js")});
    let output = source;
    fs.mkdirSync("docs/assets", { recursive: true });
    for (const [block, diagram] of source.matchAll(/^```mermaid\n([\s\S]*?)\n```$/gm)) {
      const id = crypto.createHash("sha256").update(diagram).digest("hex").slice(0, 16);
      const file = "docs/assets/flow-" + id + ".png";
      await page.evaluate(async text => {
        mermaid.initialize({startOnLoad:false, securityLevel:"strict", theme:"neutral",
          flowchart:{useMaxWidth:false, htmlLabels:false, nodeSpacing:24, rankSpacing:32}});
        const {svg} = await mermaid.render("chart", text);
        document.body.innerHTML = svg;
      }, diagram);
      await page.locator("svg").screenshot({path:file});
      const title = diagram.match(/accTitle: (.+)/)[1];
      output = output.replace(block, `![${title}](https://raw.githubusercontent.com/JacoboGGLeon/${repo}/main/${file})`);
    }
    fs.writeFileSync("README.pypi.txt", output);
  } finally {
    await browser.close();
  }
}
build().catch(error => { console.error(error); process.exitCode = 1; });
