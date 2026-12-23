# cozy-interior-to-web

A Blender modeling skill for AI agents: **reference image → cozy perspective
interior → vertex-color baked lighting → GLB that drops straight into a web
page** (Three.js). Headless Python scripts, no MCP required.

![Example render: warm bakery corner](examples/bakery-corner.png)

*Example produced by **Muse Spark** (Meta's Muse agent) following this
skill: a warm bakery corner, first-person view, 1280×720 Cycles render after
3 render–inspect–adjust iterations. The whole scene is ~26k triangles —
light enough for the web.*

## Why this skill

Generic Blender skills teach operations. This one is a finished-scene recipe,
distilled from scenes that actually shipped:

- **Completeness first** — pixel-to-meter back-projection from the reference
  image, one shared set of camera/scale constants, doors/windows/lamps defined
  once so inside and outside always match. Elements land in frame, unoccluded,
  nothing floating.
- **Low poly, web-ready** — geometry collected into (group, material) buckets,
  vertex-color baked lighting (no textures), GLB export tuned for Three.js.
  A full room wall compresses to roughly 1.1–1.5 MB.
- **A recipe, not vibes** — exact warm palette, light wattages and colors,
  detail-density rules (one hero per wall, props in groups of 3/5), rounded
  character/pet construction, and HSV/drift measurement gates so "looks warm"
  is a number, not a feeling.

## What's inside

- `SKILL.md` — the method: pixel back-projection, palette & lighting values,
  detail density, character/pet forms, checklists, measurement gates,
  failure post-mortem template.
- `scripts/helpers.py` — building blocks: palette/materials, box/rbox/beam/
  cyl/ball/grid/tube/extrude, plank walls with window holes, picture frames,
  string lights, vines/plants, interior/exterior light rigs, readable
  `text_label()` for menu boards, render & GLB export. Imports under plain
  CPython; `bpy` loads lazily.
- `scripts/bake_export.py` — vertex-color lighting bake + GLB export skeleton.
- `scripts/hsv_measure.py` — HSV/brightness measurement for renders vs.
  reference (pure Python + Pillow).

## Use

Point your agent at `SKILL.md`, or install it as a skill in your agent's
skills directory. Scripts run inside Blender headless:

```bash
blender -b --factory-startup -noaudio --python your_scene.py
```

Tested with Blender 5.3.1. Best-effort maintenance: issues and PRs welcome.

Measurement approach inspired by
[RobLe3/cc-blender-skill](https://github.com/RobLe3/cc-blender-skill) (MIT);
wording and thresholds are our own.

## 中文说明

给 AI 智能体的 Blender 建模 skill：**参考图 → 暖色透视室内 → 顶点色烘焙
光照 → 直接上网页的 GLB**（Three.js）。无界面脚本，不依赖 MCP。

上图示例由 **Muse Spark**（Meta 的 Muse 智能体）按本 skill 完成：
暖色面包房一角，第一人称视角，1280×720，3 轮「渲染—看图—改参数」，
全场景约 2.6 万三角面，网页可直接用。

优势不在单点画面，而在成品链路：像素反推定版式、元素齐全不遮挡不悬空；
低面数、顶点色烘焙、无贴图，单墙压缩后约 1.1–1.5MB；配色、灯光瓦数、
细节密度、HSV 量测门槛都是可复现的数值配方。

## License

MIT
