// Bake the game's own Canvas drawing once, while packaging. The client only reads textures.
const { readFileSync, writeFileSync, existsSync } = require('node:fs');
const { createRequire, stripTypeScriptTypes } = require('node:module');
const { join, resolve } = require('node:path');
const { chromium } = createRequire(resolve('package.json'))('@playwright/test');

async function render(source, destination, seed) {
  const code = stripTypeScriptTypes(readFileSync(source, 'utf8'));
  const moduleUrl = 'data:text/javascript;base64,' + Buffer.from(code).toString('base64');
  const installed = chromium.executablePath();
  const browser = await chromium.launch(existsSync(installed) ? { executablePath: installed } : { channel: 'chrome' });
  try {
    const page = await browser.newPage();
    const textures = await page.evaluate(async ({ url, seed }) => {
      const { fireArt, groupedGroundArt, practiceTargetArt } = await import(url);
      const cold = fireArt(0, false);
      const lit = document.createElement('canvas');
      lit.width = cold.width * 3;
      lit.height = cold.height;
      const context = lit.getContext('2d');
      for (let i = 0; i < 3; i++) context.drawImage(fireArt(i, true), i * cold.width, 0);
      // The browser places its 72x84 bullseye on a 1.9x1.6 m plane.
      // Unreal's billboard takes its width from the texture's aspect ratio.
      const drawing = practiceTargetArt();
      const target = document.createElement('canvas');
      target.height = drawing.height;
      target.width = Math.round(target.height * 1.9 / 1.6);
      target.getContext('2d').drawImage(drawing, 0, 0, target.width, target.height);
      return [cold, lit, groupedGroundArt(seed, false, 'understory'), groupedGroundArt(seed, true, 'understory'), target]
        .map(canvas => canvas.toDataURL());
    }, { url: moduleUrl, seed });
    for (const [i, name] of ['hearth-cold.png', 'hearth-lit.png', 'painted-grass.png', 'painted-earth.png', 'practice-target.png'].entries()) {
      writeFileSync(join(destination, name), Buffer.from(textures[i].split(',')[1], 'base64'));
    }
  } finally {
    await browser.close();
  }
}

render(process.argv[2], process.argv[3], Number(process.argv[4])).catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
