// The home page's exercise coach: our VRM (web/avatars/coach.vrm, a VRoid sample model) performing our own VRMA
// moves (web/motions/*.vrma, written by scripts/make_moves.py), rendered in the visitor's browser with three.js and
// three-vrm. No Perxona or other paid call. Loaded only when the visitor presses "Start the coach"; it stops
// rendering while the section is off screen.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { VRMLoaderPlugin, VRMUtils } from "@pixiv/three-vrm";
import { VRMAnimationLoaderPlugin, createVRMAnimationClip } from "@pixiv/three-vrm-animation";

export async function createCoach(host, { vrmUrl = "/static/avatars/coach.vrm", onProgress } = {}) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.setClearColor(0x000000, 0);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(26, 1, 0.1, 30);
  scene.add(new THREE.HemisphereLight(0xffffff, 0xf3e3c8, 2.3));
  const key = new THREE.DirectionalLight(0xffffff, 1.7);
  key.position.set(1.2, 2.2, 2.4);
  scene.add(key);

  const loader = new GLTFLoader();
  loader.register((parser) => new VRMLoaderPlugin(parser));
  loader.register((parser) => new VRMAnimationLoaderPlugin(parser));

  const gltf = await loader.loadAsync(vrmUrl, (e) => onProgress?.(e.total ? e.loaded / e.total : 0));
  const vrm = gltf.userData.vrm;
  VRMUtils.removeUnnecessaryVertices(gltf.scene);
  VRMUtils.combineSkeletons?.(gltf.scene);
  VRMUtils.rotateVRM0(vrm); // VRM 0.x models face away from the camera
  vrm.scene.traverse((o) => { o.frustumCulled = false; });
  scene.add(vrm.scene);

  // Frame the whole body: feet near the bottom, a little headroom.
  const box = new THREE.Box3().setFromObject(vrm.scene);
  const height = box.max.y - box.min.y || 1.6;
  const centreY = box.min.y + height * 0.5;
  const fit = () => {
    const w = host.clientWidth || 1, h = host.clientHeight || 1;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    const vFov = THREE.MathUtils.degToRad(camera.fov);
    const needH = height * 1.5;  // headroom for arms stretched up
    const needW = height * 0.95 / camera.aspect;
    const dist = Math.max(needH, needW) / (2 * Math.tan(vFov / 2));
    camera.position.set(0, centreY + height * 0.1, dist);
    camera.lookAt(0, centreY + height * 0.06, 0);
    camera.updateProjectionMatrix();
  };
  host.prepend(renderer.domElement);
  fit();
  new ResizeObserver(fit).observe(host);

  if (vrm.lookAt) {
    const target = new THREE.Object3D();
    target.position.set(0, centreY + height * 0.35, 3);
    scene.add(target);
    vrm.lookAt.target = target;
  }

  const mixer = new THREE.AnimationMixer(vrm.scene);
  const clips = new Map();
  async function clipFor(url) {
    if (!clips.has(url)) {
      const g = await loader.loadAsync(url);
      const anim = g.userData.vrmAnimations?.[0];
      if (!anim) throw new Error(`no VRM animation in ${url}`);
      clips.set(url, createVRMAnimationClip(anim, vrm));
    }
    return clips.get(url);
  }

  let action = null;
  async function play(url) {
    const clip = await clipFor(url);
    const next = mixer.clipAction(clip);
    next.reset().setLoop(THREE.LoopRepeat, Infinity).fadeIn(0.35).play();
    if (action && action !== next) action.fadeOut(0.35);
    action = next;
    return clip.duration;
  }

  // A gentle blink while idle, so the face is never frozen.
  let blinkAt = 1.5, blinkT = -1;
  const blink = (dt) => {
    const em = vrm.expressionManager;
    if (!em) return;
    blinkAt -= dt;
    if (blinkAt <= 0 && blinkT < 0) { blinkT = 0; blinkAt = 2.5 + Math.random() * 3; }
    if (blinkT >= 0) {
      blinkT += dt;
      const v = blinkT < 0.07 ? blinkT / 0.07 : Math.max(0, 1 - (blinkT - 0.07) / 0.09);
      em.setValue("blink", v);
      if (blinkT > 0.16) { blinkT = -1; em.setValue("blink", 0); }
    }
  };

  const clock = new THREE.Clock();
  let visible = true;
  let raf = 0;
  const tick = () => {
    raf = 0;
    if (!visible) return;
    const dt = Math.min(clock.getDelta(), 0.05);
    mixer.update(dt);
    blink(dt);
    vrm.update(dt);
    renderer.render(scene, camera);
    raf = requestAnimationFrame(tick);
  };
  const setVisible = (v) => {
    visible = v;
    if (v && !raf) { clock.getDelta(); raf = requestAnimationFrame(tick); }
  };
  setVisible(true);

  return { play, setVisible, setSmile: (v) => vrm.expressionManager?.setValue("happy", v) };
}
