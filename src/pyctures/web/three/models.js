/**
 * MODEL LOADING for pictures.js and Pyctures (the browser half). One copy of this file sits in
 * `public/pictures/three/` and one in `public/pyctures-web/three/`; keep them identical.
 *
 * It is loaded only by a scene that names a loader or `loadModel` / `load_model`, so a scene that
 * does not import models pays nothing for it.
 *
 *   loadModel(path, options)   a .glb / .gltf / .obj / .stl, as one Object3D (a Group you can move, spin and add to a scene)
 *   options  fit      scale it so its longest side is this long (and centre it, unless center is false)
 *            center   true / false: move the model so its middle is the Group's origin (default: only with fit)
 *            double_sided / doubleSided   draw both faces of every surface (a model with one-sided planes)
 *            shadows  true: every mesh casts and receives shadows
 *            color    the colour of an .stl (it has none of its own; default a pale steel)
 *   model.find(name)      the first mesh whose name or material name is `name` (not case sensitive; a part of the name is
 *                         tried when no whole name matches), or null: for putting a picture on a screen
 *   model.find_all(name)  every such mesh, in a list
 *   model.hide(name)      switch off every such mesh (a glass layer that dims a screen); gives how many
 *   model.animations      the clips a .glb carries (play them with THREE.AnimationMixer)
 *
 * Also exported for scenes that want to drive a loader themselves: GLTFLoader, OBJLoader, STLLoader,
 * MeshoptDecoder (a .glb compressed with meshopt opens without any setup), RoomEnvironment.
 * DRACO is NOT included: its decoder is a separate .wasm. Compress with meshopt instead.
 */
import * as THREE from './three.module.min.js'
import { GLTFLoader } from './GLTFLoader.js'
import { OBJLoader } from './OBJLoader.js'
import { STLLoader } from './STLLoader.js'
import { MeshoptDecoder } from './meshopt_decoder.module.js'
import { RoomEnvironment } from './RoomEnvironment.js'

export { GLTFLoader, OBJLoader, STLLoader, MeshoptDecoder, RoomEnvironment }

const extOf = (s) => {
  const m = /\.([a-z0-9]+)(?:[?#].*)?$/i.exec(String(s))
  return m ? m[1].toLowerCase() : ''
}
export const MODEL_TYPES = ['glb', 'gltf', 'obj', 'stl']
/** Is this a path to a model file we can open? */
export const isModelPath = (s) => typeof s === 'string' && s.length < 300 && MODEL_TYPES.includes(extOf(s))

const norm = (s) => String(s == null ? '' : s).toLowerCase()
function meshesNamed(root, key) {
  const want = norm(key)
  const all = []
  root.traverse((n) => {
    if (!n.isMesh) return
    const mats = Array.isArray(n.material) ? n.material : [n.material]
    all.push({ n, names: [norm(n.name)].concat(mats.map((m) => norm(m && m.name))) })
  })
  const whole = all.filter((e) => e.names.includes(want)).map((e) => e.n)
  if (whole.length) return whole
  return all.filter((e) => e.names.some((x) => x && x.includes(want))).map((e) => e.n)
}

/**
 * Open one model. `url`: where the file is (any URL, a blob or a data address). `opts.type`: the file type
 * when the address does not end in one. Resolves to the model's root Object3D.
 */
export async function loadModel(url, opts = {}) {
  const o = typeof opts === 'number' ? { fit: opts } : (opts || {})
  const type = norm(o.type || extOf(url))
  let model
  let animations = []
  if (type === 'glb' || type === 'gltf') {
    const loader = new GLTFLoader()
    loader.setMeshoptDecoder(MeshoptDecoder)
    const gltf = await loader.loadAsync(url)
    model = gltf.scene
    animations = gltf.animations || []
  } else if (type === 'obj') {
    model = await new OBJLoader().loadAsync(url)
  } else if (type === 'stl') {
    const geometry = await new STLLoader().loadAsync(url)
    if (!geometry.getAttribute('normal')) geometry.computeVertexNormals()
    model = new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ color: o.color == null ? 0xb4bac4 : o.color, roughness: 0.45, metalness: 0.3 }))
  } else {
    throw new Error('loadModel: cannot open a ".' + (type || '?') + '" file. Use .glb, .gltf, .obj or .stl')
  }

  const root = new THREE.Group()
  root.name = 'model'
  root.add(model)

  const doubleSided = o.doubleSided != null ? o.doubleSided : o.double_sided
  const shadows = o.shadows
  if (doubleSided || shadows) {
    model.traverse((n) => {
      if (!n.isMesh) return
      if (shadows) { n.castShadow = true; n.receiveShadow = true }
      if (doubleSided) for (const m of Array.isArray(n.material) ? n.material : [n.material]) if (m) { m.side = THREE.DoubleSide; m.needsUpdate = true }
    })
  }

  const fit = o.fit != null && o.fit !== false ? Number(o.fit) : null
  const center = o.center != null ? !!o.center : fit != null
  if (center || fit) {
    model.updateMatrixWorld(true)
    const box = new THREE.Box3().setFromObject(model, true)   // true: from the actual vertices, not the looser box of a turned mesh
    const size = box.getSize(new THREE.Vector3())
    const mid = box.getCenter(new THREE.Vector3())
    const k = fit ? fit / (Math.max(size.x, size.y, size.z) || 1) : 1
    model.scale.multiplyScalar(k)
    // The model's middle goes to the Group's origin (after scaling).
    model.position.set(-mid.x * k, -mid.y * k, -mid.z * k)
  }

  root.animations = animations
  const hide = (name, fn) => Object.defineProperty(root, name, { value: fn, enumerable: false, configurable: true, writable: true })
  hide('find', (key) => meshesNamed(root, key)[0] || null)
  hide('findAll', (key) => meshesNamed(root, key))
  hide('find_all', (key) => meshesNamed(root, key))
  // Switch off every mesh with this name or material name (a glass layer that dims a screen); gives how many.
  hide('hide', (key) => { const found = meshesNamed(root, key); for (const m of found) m.visible = false; return found.length })
  return root
}

/**
 * A `loadModel` for a scene: `resolve(path)` turns the path written in the scene into an address (the scene's own folder, or a
 * packed copy), and the file type is read from the path as written.
 */
export function makeLoadModel(resolve) {
  return (path, opts) => {
    const o = typeof opts === 'number' ? { fit: opts } : Object.assign({}, opts || {})
    if (!o.type) o.type = extOf(path)
    return loadModel(resolve ? resolve(path) : path, o)
  }
}
