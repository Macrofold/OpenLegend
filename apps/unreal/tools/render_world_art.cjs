// Bake the game's own Canvas drawing once, while packaging. The client only reads textures.
const { readFileSync, writeFileSync, existsSync } = require('node:fs');
const { createRequire } = require('node:module');
const { join, resolve } = require('node:path');
const repo = createRequire(resolve('package.json'));
const { chromium } = repo('@playwright/test');
const { transformSync } = repo('esbuild');

// Run once in the existing art bake. RGB holds relative relief at the UVs of
// the grass, litter and stone scans. Alpha is a separate 64 m field of cover.
async function groundBlend({ normals, seed }) {
  const size = 1024;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  const result = ctx.createImageData(size, size);
  const count = size * size;
  const height = new Float32Array(count);
  const wrap = (x, y) => (y & (size - 1)) * size + (x & (size - 1));
  function pack(channel, spread) {
    let energy = 0;
    for (const h of height) energy += h * h;
    const gain = spread / Math.sqrt(energy / count);
    for (let i = 0; i < count; ++i) {
      // Keep nonzero alpha so Canvas preserves the independent RGB masks.
      const limit = channel === 3 ? 88 : 127;
      result.data[4 * i + channel] = 128 + Math.max(-limit, Math.min(limit, gain * height[i]));
    }
  }

  const dx = new Float32Array(count);
  const dy = new Float32Array(count);
  for (const [channel, url] of normals.entries()) {
    const image = new Image();
    image.src = url;
    await image.decode();
    ctx.drawImage(image, 0, 0, size, size);
    const pixels = ctx.getImageData(0, 0, size, size).data;
    for (let i = 0; i < count; ++i) {
      // DirectX normals point away from peaks. Limit almost vertical slopes.
      const z = Math.max(32, pixels[4 * i + 2] - 127.5);
      dx[i] = (pixels[4 * i] - 127.5) / z;
      dy[i] = (pixels[4 * i + 1] - 127.5) / z;
    }
    // Integrate outward to both sides along each axis. Taper the end of
    // each ray so distant slopes don't echo along the edges of small leaves.
    for (let y = 0; y < size; ++y) {
      for (let x = 0; x < size; ++x) {
        let h = 0;
        for (let d = 1; d < 24; ++d) {
          const across = dx[wrap(x + d, y)] - dx[wrap(x - d, y)];
          const down = dy[wrap(x, y + d)] - dy[wrap(x, y - d)];
          h += (across + down) * (1 - d / 24);
        }
        height[y * size + x] = h;
      }
    }
    pack(channel, 43);
  }

  // Overlap soft, differently oriented swathes 4–12 metres across.
  // Wrap their contributions across the texture boundary, including corners.
  height.fill(0);
  let state = seed;
  const random = () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state / 4294967296;
  };
  for (let i = 0; i < 416; ++i) {
    const cx = random() * size;
    const cy = random() * size;
    const radius = (2 + 4 * random()) * (size / 64);
    const angle = Math.PI * random();
    const c = Math.cos(angle) / radius;
    const s = Math.sin(angle) / radius;
    const stretch = 1 + random();
    const strength = (i % 2 ? 1 : -1) * (0.5 + random());
    for (let y = Math.ceil(cy - radius); y <= cy + radius; ++y) {
      for (let x = Math.ceil(cx - radius); x <= cx + radius; ++x) {
        const u = (x - cx) * c + (y - cy) * s;
        const v = ((y - cy) * c - (x - cx) * s) * stretch;
        height[wrap(x, y)] += strength * Math.max(0, 1 - u * u - v * v) ** 2;
      }
    }
  }
  pack(3, 38);
  ctx.putImageData(result, 0, 0);
  return canvas.toDataURL();
}

async function render(source, destination, seed, slopes) {
  const drawings = transformSync(readFileSync(source, 'utf8'), {
    loader: 'ts',
    format: 'iife',
    globalName: 'OpenLegendDrawings',
  }).code;
  const installed = chromium.executablePath();
  const browser = await chromium.launch(
    existsSync(installed) ? { executablePath: installed } : { channel: 'chrome' },
  );
  try {
    const page = await browser.newPage();
    await page.addScriptTag({ content: drawings });
    const textures = await page.evaluate((seed) => {
      const { groupedGroundArt, practiceTargetArt } = globalThis.OpenLegendDrawings;
      // The browser places its 72x84 bullseye on a 1.9x1.6 m plane.
      // Unreal's billboard takes its width from the texture's aspect ratio.
      const drawing = practiceTargetArt();
      const target = document.createElement('canvas');
      target.height = drawing.height;
      target.width = Math.round((target.height * 1.9) / 1.6);
      target.getContext('2d').drawImage(drawing, 0, 0, target.width, target.height);
      // Tileable material data for the native landscape. Each octave wraps at
      // its lattice boundary. No light direction or shadow is baked into it.
      function substrate() {
        const size = 512;
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = size;
        const ctx = canvas.getContext('2d');
        const image = ctx.createImageData(size, size);
        const height = new Float32Array(size * size);
        const mix = (a, b, t) => a + (b - a) * t;
        const smooth = (t) => t * t * (3 - 2 * t);
        let state = seed;
        for (let count = 4; count <= size; count *= 2) {
          const lattice = Float32Array.from({ length: count * count }, () => {
            state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
            return state / 4294967296 - 0.5;
          });
          const at = (x, y) => lattice[(y % count) * count + (x % count)];
          for (let y = 0; y < size; ++y) {
            const v = (y * count) / size;
            const j = Math.floor(v);
            for (let x = 0; x < size; ++x) {
              const u = (x * count) / size;
              const i = Math.floor(u);
              const top = mix(at(i, j), at(i + 1, j), smooth(u - i));
              const bottom = mix(at(i, j + 1), at(i + 1, j + 1), smooth(u - i));
              height[y * size + x] += mix(top, bottom, smooth(v - j)) * (4 / count) ** 0.43;
            }
          }
        }
        const at = (x, y) => height[((y + size) % size) * size + ((x + size) % size)];
        for (let y = 0; y < size; ++y) {
          for (let x = 0; x < size; ++x) {
            const i = 4 * (y * size + x);
            image.data[i] = 128 + 290 * (at(x - 1, y) - at(x + 1, y));
            image.data[i + 1] = 128 + 290 * (at(x, y - 1) - at(x, y + 1));
            image.data[i + 2] = 128 + 128 * at(x, y);
            image.data[i + 3] = 255;
          }
        }
        ctx.putImageData(image, 0, 0);
        return canvas;
      }
      return [
        groupedGroundArt(seed, false, 'understory'),
        groupedGroundArt(seed, true, 'understory'),
        substrate(),
        target,
      ].map((canvas) => canvas.toDataURL());
    }, seed);
    for (const [i, name] of [
      'painted-grass.png',
      'painted-earth.png',
      'substrate.png',
      'practice-target.png',
    ].entries()) {
      writeFileSync(join(destination, name), Buffer.from(textures[i].split(',')[1], 'base64'));
    }
    const normals = slopes.map(
      (path) => 'data:image/jpeg;base64,' + readFileSync(path).toString('base64'),
    );
    const blend = await page.evaluate(groundBlend, { normals, seed });
    writeFileSync(
      join(destination, 'ground-blend.png'),
      Buffer.from(blend.split(',')[1], 'base64'),
    );
  } finally {
    await browser.close();
  }
}

render(process.argv[2], process.argv[3], Number(process.argv[4]), process.argv.slice(5)).catch(
  (error) => {
    console.error(error);
    process.exitCode = 1;
  },
);
