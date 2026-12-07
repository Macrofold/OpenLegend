// Rasterize the selected drawing at build time. In game, Slate independently
// blurs the live world, lays out the panel and moves the two light layers.
const { createRequire } = require('node:module');
const { readFileSync, writeFileSync, existsSync } = require('node:fs');
const { join, resolve } = require('node:path');
const repo = createRequire(resolve('package.json'));
const { chromium } = repo('@playwright/test');
const { transformSync } = repo('esbuild');

async function render(source, destination, hudTokens) {
  const recipe = transformSync(readFileSync(source, 'utf8'), {
    loader: 'ts',
    format: 'iife',
    globalName: 'OpenLegendGlass',
  }).code;
  const installed = chromium.executablePath();
  const browser = await chromium.launch({
    ...(existsSync(installed) ? { executablePath: installed } : { channel: 'chrome' }),
    args: ['--disable-gpu'],
  });
  try {
    const gradients = JSON.parse(readFileSync(hudTokens, 'utf8'));
    const page = await browser.newPage({
      viewport: { width: 72, height: 72 },
      deviceScaleFactor: 3,
    });
    await page.setContent(
      '<style>body{margin:0} div{position:absolute;border-radius:50%} #rim{inset:0} #face{inset:2px} #sky{inset:19%;mask-image:radial-gradient(closest-side,black 30%,transparent 100%)}</style><div id="rim"></div><div id="face"></div><div id="sky"></div>',
    );
    await page.evaluate((g) => {
      for (const [id, key] of [
        ['rim', 'metal-gold-rim'],
        ['face', 'daylight-dial-face'],
        ['sky', 'daylight-dial-sky'],
      ])
        document.getElementById(id).style.background = g[key];
    }, gradients);
    await page.screenshot({ path: join(destination, 'daylight-face.png'), omitBackground: true });
    for (const [name, size, rim, filled] of [
      ['seal-rim', 40, 4, true],
      ['hud-seal-rim', 32, 2, true],
      ['hud-map-rim', 206, 3, false],
      ['hud-map-rim-compact', 160, 3, false],
    ]) {
      await page.setViewportSize({ width: size, height: size });
      const gold = gradients['metal-gold-rim'];
      const material = filled
        ? `border:${rim}px solid transparent;background:linear-gradient(#141c11,#141c11) padding-box,${gold} border-box`
        : `padding:${rim}px;background:${gold};mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);mask-composite:exclude`;
      await page.setContent(
        `<style>body{margin:0}div{box-sizing:border-box;width:${size}px;height:${size}px;border-radius:50%;${material}}</style><div></div>`,
      );
      await page.evaluate(
        () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
      );
      await page.screenshot({ path: join(destination, name + '.png'), omitBackground: true });
    }

    // The shadow sits outside a transparent 48px reference. The native brush
    // preserves the corners and quiet side fades without changing the hit box.
    for (const [name, outset, radius] of [
      ['shadow-panel', 128, 10],
      ['shadow-tooltip', 64, 10],
      ['primary-glow', 48, 6],
      ['selected-glow', 48, 6],
    ]) {
      const size = 48 + 2 * outset;
      await page.setViewportSize({ width: size, height: size });
      // Add warmth to the same baked control glow without changing its
      // shape, the shared palette, or the number of draws in Slate.
      const reinforcement = name.endsWith('-glow') ? '<div style="opacity:0.4"></div>' : '';
      await page.setContent(
        `<style>body{margin:0}div{position:absolute;inset:${outset}px;width:48px;height:48px;border-radius:${radius}px;box-shadow:${gradients[name]}}</style><div></div>${reinforcement}`,
      );
      await page.evaluate(
        () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
      );
      await page.screenshot({
        path: join(destination, name + '.png'),
        omitBackground: true,
        scale: 'css',
      });
    }

    await page.setViewportSize({ width: 256, height: 160 });
    await page.setContent(
      `<style>body{margin:0;background:radial-gradient(ellipse at 50% 40%,${gradients['highlight-quiet']},transparent 65%),${gradients.canvas}}</style>`,
    );
    await page.evaluate(
      () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
    );
    await page.screenshot({ path: join(destination, 'entry-backdrop.png'), scale: 'css' });
    await page.addScriptTag({ content: recipe });
    const textures = await page.evaluate(async () => {
      const art = globalThis.OpenLegendGlass;
      const size = { width: 512, height: 384 };
      const seed = 1739;
      const radius = 10;
      const result = {};
      const canvas = document.createElement('canvas');
      canvas.width = size.width;
      canvas.height = size.height;
      const ctx = canvas.getContext('2d');
      async function layer(svg) {
        const bitmap = new Image();
        bitmap.src =
          'data:image/svg+xml;charset=utf-8,' +
          encodeURIComponent(svg.replace('width="100%" height="100%"', 'width="512" height="384"'));
        await bitmap.decode();
        ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      }
      function clear() {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
      }
      function save(name) {
        result[name] = canvas.toDataURL('image/png').split(',')[1];
      }
      ctx.save();
      ctx.beginPath();
      ctx.roundRect(0, 0, size.width, size.height, radius);
      ctx.clip();
      await layer(art.createGlassSvg(seed));
      await layer(art.createStoneSvg(seed, size, 'jade-cloud'));
      save('jade-pane');
      ctx.restore();
      for (const night of [false, true]) {
        const tone = night ? 'night' : 'day';
        const lamp = night ? '255,179,105' : '255,222,165';
        clear();
        ctx.save();
        ctx.beginPath();
        ctx.roundRect(0, 0, size.width, size.height, radius);
        ctx.clip();
        // The lamp and its transmission mask stay still as the pointer moves.
        ctx.save();
        ctx.translate(size.width / 2, 0);
        ctx.scale(size.width * (night ? 0.75 : 0.52), size.height * (night ? 0.86 : 0.53));
        const light = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
        if (night) {
          // A warm core and a darker ember-colored falloff sit within the
          // glass, so the lower panel and text keep their contrast.
          light.addColorStop(0, 'rgba(255,195,135,.44)');
          light.addColorStop(0.35, 'rgba(' + lamp + ',.26)');
          light.addColorStop(0.76, 'rgba(238,144,75,.05)');
        } else {
          light.addColorStop(0, 'rgba(' + lamp + ',.2)');
        }
        light.addColorStop(1, 'rgba(' + lamp + ',0)');
        ctx.fillStyle = light;
        ctx.fillRect(-1, -1, 2, 2);
        ctx.restore();
        ctx.globalCompositeOperation = 'destination-in';
        await layer(art.createLightMaskSvg(seed, 'jade-cloud'));
        ctx.globalCompositeOperation = 'source-over';
        save('jade-lamp-' + tone);
        clear();
        await layer(art.createBezelSvg(seed, size, radius, night ? '#ffba78' : '#ffdfa8'));
        ctx.save();
        ctx.translate(size.width / 2, 1);
        ctx.scale(size.width * 0.24, 15);
        const halo = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
        halo.addColorStop(0, 'rgba(' + lamp + (night ? ',.52)' : ',.38)'));
        halo.addColorStop(0.6, 'rgba(' + lamp + (night ? ',.10)' : ',.06)'));
        halo.addColorStop(1, 'rgba(' + lamp + ',0)');
        ctx.fillStyle = halo;
        ctx.fillRect(-1, -1, 2, 2);
        ctx.restore();
        save('jade-rim-' + tone);
        ctx.restore();
        for (let i = 0; i < art.JADE_LIGHT.layers.length; i++) {
          canvas.width = Math.round(size.width * 1.4 * art.JADE_POOL_SCALE);
          canvas.height = Math.round(size.height * 1.4 * art.JADE_POOL_SCALE);
          await layer(
            art.createPoolSvg(
              seed,
              i,
              canvas.width,
              canvas.height,
              size.width * 0.2 * art.JADE_POOL_SCALE,
              size.height * 0.2 * art.JADE_POOL_SCALE,
              night ? [1, 179 / 255, 105 / 255] : undefined,
            ),
          );
          if (night) {
            // Intensify the low-opacity pools offline. Their runtime motion
            // still uses the same two textures and existing draw calls.
            ctx.save();
            ctx.globalAlpha = 0.4;
            ctx.drawImage(canvas, 0, 0);
            ctx.restore();
          }
          save('jade-pool-' + tone + '-' + i);
        }
        canvas.width = size.width;
        canvas.height = size.height;
      }
      return result;
    });
    for (const [name, bytes] of Object.entries(textures))
      writeFileSync(join(destination, name + '.png'), Buffer.from(bytes, 'base64'));
  } finally {
    await browser.close();
  }
}
render(...process.argv.slice(2)).catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
