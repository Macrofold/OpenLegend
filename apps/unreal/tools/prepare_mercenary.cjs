// Assemble the browser's released body, restored paint, fitted face and cape for
// Unreal's glTF importer. Sample the original cloth solver at cook time; play
// reads ordinary skeletal clips and blend shapes without a second solver.
const fs = require('node:fs');
const path = require('node:path');
const { createRequire } = require('node:module');
const repo = createRequire(path.resolve('package.json'));
const work = fs.realpathSync(path.dirname(process.argv[2]));
// package.py stages this tool at <work>/project/tools and the picked sources at <work>.
if (work !== path.resolve(__dirname, '../..')) {
  throw new Error(
    'The mercenary sources must be in the same staged package directory as this tool.',
  );
}
const sources = JSON.parse(fs.readFileSync(process.argv[2]));
const output = process.argv[3];

function readGlb(file) {
  const data = fs.readFileSync(file);
  const end = 20 + data.readUInt32LE(12);
  return { json: JSON.parse(data.subarray(20, end)), binary: data.subarray(end + 8) };
}
const { json: model, binary } = readGlb(sources.body);
const motion = readGlb(sources.motion);
const raw = [binary];
let length = binary.length;
function addView(bytes) {
  const pad = (4 - (length % 4)) % 4;
  raw.push(Buffer.alloc(pad), bytes);
  length += pad;
  const view =
    model.bufferViews.push({ buffer: 0, byteOffset: length, byteLength: bytes.length }) - 1;
  length += bytes.length;
  return view;
}
function addAccessor(values, type, ArrayType = Float32Array) {
  const data = ArrayType.from(values);
  const components = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 }[type];
  const entry = {
    type,
    count: data.length / components,
    componentType: ArrayType === Uint16Array ? 5123 : 5126,
    bufferView: addView(Buffer.from(data.buffer)),
  };
  if (type === 'VEC3' || type === 'SCALAR') {
    entry.min = Array(components).fill(Infinity);
    entry.max = Array(components).fill(-Infinity);
    data.forEach((v, i) => {
      const c = i % components;
      entry.min[c] = Math.min(entry.min[c], v);
      entry.max[c] = Math.max(entry.max[c], v);
    });
  }
  return model.accessors.push(entry) - 1;
}
function floats(asset, index) {
  const a = asset.json.accessors[index],
    view = asset.json.bufferViews[a.bufferView];
  const start = asset.binary.byteOffset + (view.byteOffset || 0) + (a.byteOffset || 0);
  return new Float32Array(
    asset.binary.buffer,
    start,
    a.count * { SCALAR: 1, VEC3: 3, VEC4: 4, MAT4: 16 }[a.type],
  );
}
function writeGlb() {
  model.buffers = [{ byteLength: length }];
  const json = Buffer.from(JSON.stringify(model)),
    jsonPad = (4 - (json.length % 4)) % 4,
    binPad = (4 - (length % 4)) % 4;
  const head = Buffer.alloc(20),
    bin = Buffer.alloc(8);
  head.write('glTF');
  head.writeUInt32LE(2, 4);
  head.writeUInt32LE(28 + json.length + jsonPad + length + binPad, 8);
  head.writeUInt32LE(json.length + jsonPad, 12);
  head.write('JSON', 16);
  bin.writeUInt32LE(length + binPad);
  bin.write('BIN\0', 4);
  fs.writeFileSync(
    output,
    Buffer.concat([head, json, Buffer.alloc(jsonPad, 32), bin, ...raw, Buffer.alloc(binPad)]),
  );
}

// Compile the exact browser revision's cloth code for a headless graphics device.
const helper = path.join(work, 'cloth-bake.cjs');
repo('esbuild').buildSync({
  stdin: {
    contents: `export * as pc from 'playcanvas'; export {CapeCloth} from './mercenary-cloth';`,
    resolveDir: work,
  },
  bundle: true,
  format: 'cjs',
  platform: 'node',
  outfile: helper,
  nodePaths: [path.resolve('apps/client/node_modules'), path.resolve('node_modules')],
});
const { pc, CapeCloth } = require('../../cloth-bake.cjs');
const canvas = {
  id: 'cape-bake',
  width: 1,
  height: 1,
  addEventListener() {},
  removeEventListener() {},
};
const device = new pc.NullGraphicsDevice(canvas);
const app = new pc.Application(canvas, { graphicsDevice: device });
const root = new pc.Entity('Mercenary', app);
app.root.addChild(root);
const nodes = model.nodes.map((n) => {
  const e = new pc.Entity(n.name, app);
  if (n.translation) e.setLocalPosition(...n.translation);
  if (n.rotation) e.setLocalRotation(...n.rotation);
  if (n.scale) e.setLocalScale(...n.scale);
  return e;
});
model.nodes.forEach((n, i) => (n.children || []).forEach((c) => nodes[i].addChild(nodes[c])));
root.addChild(nodes[model.scenes[0].nodes[0]]);
const grid = JSON.parse(fs.readFileSync(sources.cloth));
const material = new pc.StandardMaterial(),
  empty = new pc.Mesh(device);
for (const patch of grid.patches) {
  const source = nodes.find((n) => n.name.includes(patch.name));
  source.addComponent('render', {
    meshInstances: [0, 1].map(() => new pc.MeshInstance(empty, material, source)),
  });
}
const cloth = new CapeCloth(app, root, 1, grid);
const skin = model.skins[0];
const meshRootIndex = model.scenes[0].nodes[0];
const jointMatrices = [...floats({ json: model, binary }, skin.inverseBindMatrices)];
const rigJoint = skin.joints.push(meshRootIndex) - 1;
jointMatrices.push(...nodes[meshRootIndex].getWorldTransform().clone().invert().data);
skin.inverseBindMatrices = addAccessor(jointMatrices, 'MAT4');

function rigidAttributes(count, joint) {
  const joints = new Uint16Array(count * 4),
    weights = new Float32Array(count * 4);
  for (let i = 0; i < count; i++) {
    joints[4 * i] = joint;
    weights[4 * i] = 1;
  }
  return {
    JOINTS_0: addAccessor(joints, 'VEC4', Uint16Array),
    WEIGHTS_0: addAccessor(weights, 'VEC4'),
  };
}
function paint(name, file) {
  const material = model.materials.find((m) => m.name.includes(name));
  const texture = material.pbrMetallicRoughness.baseColorTexture;
  // The original diffuse and emissive slots can share the same texture.
  model.images[model.textures[texture.index].source] = {
    bufferView: addView(fs.readFileSync(file)),
    mimeType: 'image/png',
  };
  delete material.emissiveTexture;
  material.emissiveFactor = [0, 0, 0];
  material.pbrMetallicRoughness.metallicFactor = 0;
}
paint('material atlas', sources.bodyPaint);
paint('peacock embroidery', sources.capePaint);

const face = JSON.parse(fs.readFileSync(sources.face));
const head = model.nodes.findIndex((n) => n.name === 'Head');
const body = model.meshes.find((m) => m.name === 'char1');
const bodyBounds = model.accessors[body.primitives[0].attributes.POSITION];
const neutralHeight = bodyBounds.max[1] - bodyBounds.min[1];
const faceParts = face.regions.map((r) => {
  const positions = [],
    normals = [];
  const bind = nodes[head].getWorldTransform();
  for (let i = 0; i < r.positions.length; i += 3) {
    const p = bind.transformPoint(new pc.Vec3(...r.positions.slice(i, i + 3)));
    positions.push(p.x, p.y, p.z);
    const n = bind.transformVector(new pc.Vec3(...r.normals.slice(i, i + 3))).normalize();
    normals.push(n.x, n.y, n.z);
  }
  const c = new pc.Color().fromString(face.palette[r.name]).linear();
  const material =
    model.materials.push({
      name: 'Face ' + r.name,
      pbrMetallicRoughness: {
        baseColorFactor: [c.r, c.g, c.b, 1],
        metallicFactor: 0,
        roughnessFactor: 1,
      },
    }) - 1;
  return {
    attributes: {
      POSITION: addAccessor(positions, 'VEC3'),
      NORMAL: addAccessor(normals, 'VEC3'),
      ...rigidAttributes(positions.length / 3, skin.joints.indexOf(head)),
    },
    indices: addAccessor(r.indices, 'SCALAR', Uint16Array),
    material,
  };
});
body.primitives.push(...faceParts);

const poseAccessors = new Map();
function copyMotionData(index) {
  if (!poseAccessors.has(index)) {
    const a = motion.json.accessors[index];
    poseAccessors.set(index, addAccessor(floats(motion, index), a.type));
  }
  return poseAccessors.get(index);
}
// Sample the same original skeleton and smooth clips as the browser. Run at its
// authored ground speed while solving so the back panel trails a moving body.
const samples = [];
model.animations = motion.json.animations
  .filter((a) => ['Idle', 'Run'].includes(a.name))
  .map((original) => {
    const anim = structuredClone(original);
    const channels = anim.channels.map((ch) => {
      const sampler = original.samplers[ch.sampler],
        sourceName = motion.json.nodes[ch.target.node].name;
      ch.target.node = model.nodes.findIndex((n) => n.name === sourceName);
      return {
        entity: nodes[ch.target.node],
        path: ch.target.path,
        times: floats(motion, sampler.input),
        values: floats(motion, sampler.output),
      };
    });
    anim.samplers.forEach((s) => {
      s.input = copyMotionData(s.input);
      s.output = copyMotionData(s.output);
    });
    const duration = Math.max(...channels.map((c) => c.times.at(-1)));
    const count = Math.max(2, Math.ceil(duration * 20)),
      steps = count * 3,
      dt = duration / steps;
    const speed = anim.name === 'Run' ? 5.124 : 0;
    root.setLocalPosition(0, 0, 0);
    function pose(t) {
      for (const c of channels) {
        let hi = c.times.findIndex((x) => x >= t);
        if (hi < 0) hi = c.times.length - 1;
        const lo = Math.max(0, hi - 1),
          f = hi === lo ? 0 : (t - c.times[lo]) / (c.times[hi] - c.times[lo]);
        const rot = c.path === 'rotation',
          width = rot ? 4 : 3;
        const a = c.values.subarray(lo * width, (lo + 1) * width),
          b = c.values.subarray(hi * width, (hi + 1) * width);
        if (rot)
          c.entity.setLocalRotation(new pc.Quat().slerp(new pc.Quat(...a), new pc.Quat(...b), f));
        else {
          const v = new pc.Vec3().lerp(new pc.Vec3(...a), new pc.Vec3(...b), f);
          if (c.path === 'translation') c.entity.setLocalPosition(v);
          else c.entity.setLocalScale(v);
        }
      }
    }
    pose(0);
    cloth.reset();
    const at = samples.length;
    for (let tick = 0; tick < steps * 3; tick++) {
      const z = tick * dt * speed;
      root.setLocalPosition(0, 0, z);
      pose((tick % steps) * dt);
      cloth.update(dt, true);
      if (tick >= steps * 2 && tick % 3 === 0)
        samples.push(
          cloth.patches.map((p) => Array.from(p.positions, (v, i) => v - (i % 3 === 2 ? z : 0))),
        );
    }
    return Object.assign(anim, { bake: { at, count, duration } });
  });

// One garment shares the four panels' poses. Each frame blends two targets.
// Keep clasps in the body mesh so they follow the same animated skeleton.
for (const node of model.nodes.filter((n) => n.skin === 0 && model.meshes[n.mesh] !== body)) {
  body.primitives.push(...model.meshes[node.mesh].primitives);
  delete node.mesh;
  delete node.skin;
}
const patchNodes = cloth.patches.map((p) => model.nodes.find((n) => n.name.includes(p.name)));
const capeNode = patchNodes[0];
const cape = model.meshes[capeNode.mesh];
for (const node of patchNodes.slice(1)) delete node.mesh;
capeNode.skin = 0;
const points = grid.patches.flatMap((p) => p.positions),
  uvs = grid.patches.flatMap((p) => p.uvs);
const indices = cloth.patches.flatMap((patch) => patch.indices.map((i) => i + patch.start));
const normals = pc.calculateNormals(points, indices);
const delta = (pose, rest) =>
  addAccessor(
    pose.map((v, i) => v - rest[i]),
    'VEC3',
  );
const targets = samples.map((frame) => {
  const pose = frame.flat();
  return {
    POSITION: delta(pose, points),
    NORMAL: delta(pc.calculateNormals(pose, indices), normals),
  };
});
const attrs = {
  POSITION: addAccessor(points, 'VEC3'),
  NORMAL: addAccessor(normals, 'VEC3'),
  TEXCOORD_0: addAccessor(uvs, 'VEC2'),
  ...rigidAttributes(points.length / 3, rigJoint),
};
const originalMaterials = cape.primitives.map((p) => p.material);
cape.primitives = originalMaterials.map((material, side) => {
  const winding = [...indices];
  if (side)
    for (let j = 0; j < winding.length; j += 3)
      [winding[j], winding[j + 1]] = [winding[j + 1], winding[j]];
  model.materials[material].doubleSided = false;
  return {
    attributes: attrs,
    indices: addAccessor(winding, 'SCALAR', Uint16Array),
    targets,
    material,
  };
});
cape.weights = Array(samples.length).fill(0);
cape.extras = { targetNames: samples.map((_, i) => 'CapePose' + i) };
for (const a of model.animations) {
  const { at, count, duration } = a.bake;
  const times = [],
    weights = new Float32Array((count + 1) * samples.length);
  for (let f = 0; f <= count; f++) {
    times.push((f * duration) / count);
    weights[f * samples.length + at + (f % count)] = 1;
  }
  const sampler =
    a.samplers.push({
      input: addAccessor(times, 'SCALAR'),
      output: addAccessor(weights, 'SCALAR'),
      interpolation: 'LINEAR',
    }) - 1;
  a.channels.push({ sampler, target: { node: model.nodes.indexOf(capeNode), path: 'weights' } });
  delete a.bake;
}
for (const node of model.nodes)
  if (node.mesh !== undefined) node.mesh = model.meshes[node.mesh] === body ? 0 : 1;
model.meshes = [body, cape];
cloth.destroy();
writeGlb();
console.log(neutralHeight);
