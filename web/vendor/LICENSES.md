# Third-party code in web/vendor

Used only by the home page's exercise coach (`web/home.js`), loaded when a visitor presses "Start the coach".

| Package | Version | Licence | Source |
|---|---|---|---|
| three.js (`three.module.js`, `GLTFLoader.js`, `BufferGeometryUtils.js`) | 0.169.0 | MIT | https://github.com/mrdoob/three.js |
| @pixiv/three-vrm (`three-vrm.module.min.js`) | 3.1.0 | MIT | https://github.com/pixiv/three-vrm |
| @pixiv/three-vrm-animation (`three-vrm-animation.module.min.js`) | 3.1.0 | MIT | https://github.com/pixiv/three-vrm |

Vendored so the page runs without a CDN or a build step.
