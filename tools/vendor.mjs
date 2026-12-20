// Keep the Python-only install and the container independent of npm and CDNs.
import { build } from 'esbuild';
import { copyFile } from 'node:fs/promises';
const out = 'public/vendor/';
await build({
  stdin: {
    resolveDir: process.cwd(),
    contents: `
      export {Engine} from '@babylonjs/core/Engines/engine.js';
      export {Scene} from '@babylonjs/core/scene.js';
      export {FreeCamera} from '@babylonjs/core/Cameras/freeCamera.js';
      export {Color3, Color4} from '@babylonjs/core/Maths/math.color.js';
      export {Vector3} from '@babylonjs/core/Maths/math.vector.js';
      export {Mesh} from '@babylonjs/core/Meshes/mesh.js';
      export {VertexData} from '@babylonjs/core/Meshes/mesh.vertexData.js';
      export {TransformNode} from '@babylonjs/core/Meshes/transformNode.js';
      export {CreateBox} from '@babylonjs/core/Meshes/Builders/boxBuilder.js';
      export {StandardMaterial} from '@babylonjs/core/Materials/standardMaterial.js';
      export {DynamicTexture} from '@babylonjs/core/Materials/Textures/dynamicTexture.js';
      import '@babylonjs/core/Engines/Extensions/engine.dynamicTexture.js';
      import '@babylonjs/core/Culling/ray.js';
    `,
  },
  minify: true,
  bundle: true,
  format: 'esm',
  outfile: out + 'babylon.js',
});
for (const file of ['license.md', 'NOTICE.md']) {
  await copyFile('node_modules/@babylonjs/core/' + file, out + 'babylon-' + file);
}
for (const [font, weight] of [
  ['nunito', 800],
  ['russo-one', 400],
]) {
  const base = 'node_modules/@fontsource/' + font + '/';
  await copyFile(base + 'LICENSE', out + font + '-LICENSE.txt');
  await copyFile(base + 'files/' + font + '-latin-' + weight + '-normal.woff2', out + font + '.woff2');
}
