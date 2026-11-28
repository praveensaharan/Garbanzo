"""Writes Okaeri's exercise and dance steps as VRMA clips (VRM Animation 1.0), so the avatar can show a move.

    .venv/bin/python scripts/make_moves.py          # → web/motions/*.vrma and web/motions/moves.json

Every step is original and gentle, made for a child of 6 to 10 copying it at the front door: no jumping, nothing
on one leg for long. Each clip is 8 counts at 100 beats a minute (4.8 s) and loops cleanly (it ends in the pose it
starts in).

How the file is built (standard library only):
* A humanoid skeleton in the VRM 1.0 rest pose (T-pose, every node rotation the identity, facing +Z, the
  character's left is +X), with roughly adult proportions (hips 1.0 m up). Players retarget it to any VRM.
* One glTF animation per clip: a rotation track for every bone and a translation track for the hips, sampled
  at 30 frames a second with eased motion between counts.
* The VRMC_vrm_animation extension maps each humanoid bone name to its node.
"""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "web" / "motions"
FPS = 30
COUNT_S = 0.6                     # one count at 100 bpm
COUNTS = 8

# bone: (parent, rest translation relative to the parent, metres)
SKELETON: dict[str, tuple[str | None, tuple[float, float, float]]] = {
    "hips": (None, (0.0, 1.0, 0.0)),
    "spine": ("hips", (0.0, 0.10, 0.0)),
    "chest": ("spine", (0.0, 0.12, 0.0)),
    "neck": ("chest", (0.0, 0.20, 0.0)),
    "head": ("neck", (0.0, 0.10, 0.0)),
    "leftUpperArm": ("chest", (0.17, 0.15, 0.0)),
    "leftLowerArm": ("leftUpperArm", (0.27, 0.0, 0.0)),
    "leftHand": ("leftLowerArm", (0.25, 0.0, 0.0)),
    "rightUpperArm": ("chest", (-0.17, 0.15, 0.0)),
    "rightLowerArm": ("rightUpperArm", (-0.27, 0.0, 0.0)),
    "rightHand": ("rightLowerArm", (-0.25, 0.0, 0.0)),
    "leftUpperLeg": ("hips", (0.09, -0.06, 0.0)),
    "leftLowerLeg": ("leftUpperLeg", (0.0, -0.42, 0.0)),
    "leftFoot": ("leftLowerLeg", (0.0, -0.42, 0.0)),
    "rightUpperLeg": ("hips", (-0.09, -0.06, 0.0)),
    "rightLowerLeg": ("rightUpperLeg", (0.0, -0.42, 0.0)),
    "rightFoot": ("rightLowerLeg", (0.0, -0.42, 0.0)),
}
BONES = list(SKELETON)


# ---------------------------------------------------------------- rotations (glTF order: x, y, z, w)
def axis_angle(axis: str, degrees: float) -> tuple[float, float, float, float]:
    half = math.radians(degrees) / 2
    s, c = math.sin(half), math.cos(half)
    return {"x": (s, 0.0, 0.0, c), "y": (0.0, s, 0.0, c), "z": (0.0, 0.0, s, c)}[axis]


def mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def rot(*steps: tuple[str, float]):
    """Rotations applied in order, each about the bone's own (local) axes."""
    q = (0.0, 0.0, 0.0, 1.0)
    for axis, deg in steps:
        q = mul(q, axis_angle(axis, deg))
    return q


def slerp(a, b, t):
    dot = sum(x * y for x, y in zip(a, b))
    if dot < 0:
        b, dot = tuple(-x for x in b), -dot
    if dot > 0.9995:
        q = tuple(x + (y - x) * t for x, y in zip(a, b))
    else:
        theta = math.acos(dot)
        s = math.sin(theta)
        wa, wb = math.sin((1 - t) * theta) / s, math.sin(t * theta) / s
        q = tuple(wa * x + wb * y for x, y in zip(a, b))
    n = math.sqrt(sum(x * x for x in q))
    return tuple(x / n for x in q)


def ease(t: float) -> float:
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- poses
# Arms: in the rest pose the left arm points +X. About z, +90 raises it overhead and -90 lowers it to the side
# (mirrored for the right arm). About y, -90 swings the left arm forward (+Z), +90 the right arm.
# Legs: about x, a negative angle lifts the knee forward; the lower leg bends back with a positive angle.
ARMS_DOWN = {"leftUpperArm": rot(("z", -72)), "rightUpperArm": rot(("z", 72)),
             "leftLowerArm": rot(("z", -8)), "rightLowerArm": rot(("z", 8))}
ARMS_UP = {"leftUpperArm": rot(("z", 84)), "rightUpperArm": rot(("z", -84)),
           "leftLowerArm": rot(("z", 4)), "rightLowerArm": rot(("z", -4))}
ARMS_FORWARD = {"leftUpperArm": rot(("y", -88), ("z", -6)), "rightUpperArm": rot(("y", 88), ("z", 6))}
STAND = {"hips_t": (0.0, 0.0, 0.0)}


def pose(*parts: dict, **extra) -> dict:
    out: dict = {}
    for part in (STAND, ARMS_DOWN, *parts):
        out.update(part)
    out.update(extra)
    return out


def bend(side_deg: float) -> dict:          # a side bend: + to the child's left (+X)
    return {"spine": rot(("z", -side_deg * 0.55)), "chest": rot(("z", -side_deg * 0.45)),
            "head": rot(("z", side_deg * 0.2))}


SQUAT = {"hips_t": (0.0, -0.17, -0.08),
         "spine": rot(("x", 16)), "neck": rot(("x", -10)),
         "leftUpperLeg": rot(("x", -45)), "rightUpperLeg": rot(("x", -45)),
         "leftLowerLeg": rot(("x", 75)), "rightLowerLeg": rot(("x", 75)),
         "leftFoot": rot(("x", -30)), "rightFoot": rot(("x", -30))}


def knee_up(side: str) -> dict:             # marching: one knee up, the other arm swings forward a little
    other = "right" if side == "left" else "left"
    # a hanging arm swings forward about the chest's x axis (applied after lowering it, in the parent's frame)
    return {f"{side}UpperLeg": rot(("x", -58)), f"{side}LowerLeg": rot(("x", 62)), f"{side}Foot": rot(("x", -4)),
            f"{other}UpperArm": mul(rot(("x", -22)), ARMS_DOWN[f"{other}UpperArm"]),
            "hips_t": (0.0, 0.01, 0.0)}


def wave(lean: float, hand: float) -> dict:  # the dance: arms up, a sway, the hands waving
    return {"hips_t": (lean * 0.012, 0.0, 0.0), "spine": rot(("z", -lean * 7)), "head": rot(("z", lean * 6)),
            "leftUpperArm": rot(("z", 70 + hand * 8)), "rightUpperArm": rot(("z", -70 + hand * 8)),
            "leftLowerArm": rot(("z", 25 + hand * 22)), "rightLowerArm": rot(("z", -25 + hand * 22))}


# Each step: key poses at count boundaries (count 0 … 8; the last equals the first so the clip loops).
STEPS = [
    {"id": "nobi", "name": "のびのび", "en": "Stretch up", "say": "うでを うえに、のびーる",
     "keys": {0: pose(), 2: pose(ARMS_UP), 3: pose(ARMS_UP, hips_t=(0.0, 0.03, 0.0)), 4: pose(ARMS_UP),
              6: pose(), 8: pose()}},
    {"id": "yoko", "name": "よこまげ", "en": "Side bend", "say": "よこに、ぐーっと まげて",
     "keys": {0: pose(ARMS_UP), 2: pose(ARMS_UP, bend(22)), 4: pose(ARMS_UP), 6: pose(ARMS_UP, bend(-22)),
              8: pose(ARMS_UP)}},
    {"id": "hiza", "name": "ひざまげ", "en": "Knee bend", "say": "ひざを まげて、のばして",
     "keys": {0: pose(ARMS_FORWARD), 2: pose(ARMS_FORWARD, SQUAT), 4: pose(ARMS_FORWARD),
              6: pose(ARMS_FORWARD, SQUAT), 8: pose(ARMS_FORWARD)}},
    {"id": "ashibumi", "name": "あしぶみ", "en": "March on the spot", "say": "その ばで、あしぶみ",
     "keys": {i: pose() for i in range(0, 9, 2)} | {i: pose(knee_up("left" if i in (1, 5) else "right")) for i in (1, 3, 5, 7)}},
    {"id": "dance", "name": "おかえりダンス", "en": "The Okaeri dance", "say": "ゆらゆら、てを ふって",
     "keys": {0: pose(wave(0, 0)), 1: pose(wave(1, 1)), 2: pose(wave(0, -1)), 3: pose(wave(-1, 1)),
              4: pose(wave(0, -1)), 5: pose(wave(1, 1)), 6: pose(wave(0, -1)), 7: pose(wave(-1, 1)),
              8: pose(wave(0, 0))}},
]


LEAD_IN = 2    # counts before each step in a routine: the coach says the step's name and moves into its first pose

# Routines: steps in order. Each step is LEAD_IN + COUNTS counts long, so the code can time the counting voice.
ROUTINES = {
    "genki": ["nobi", "yoko", "dance"],          # stretch, side bend, the Okaeri dance (18 s): the demo routine
    "ugoku": ["hiza", "ashibumi", "dance"],      # knee bends, marching, the dance (18 s)
}


def routine_keys(step_ids: list[str]) -> dict[int, dict]:
    by_id = {s["id"]: s for s in STEPS}
    keys: dict[int, dict] = {}
    offset, previous_end = 0, pose()
    for sid in step_ids:
        step = by_id[sid]["keys"]
        keys[offset] = previous_end                       # lead-in: ease from the last pose into this step's first
        for count, key in step.items():
            keys[offset + LEAD_IN + count] = key
        previous_end = step[max(step)]
        offset += LEAD_IN + COUNTS
    keys[offset + 1] = pose()                             # one count to settle back to standing
    return keys


def sample(keys: dict[int, dict]) -> tuple[list[float], dict[str, list], list]:
    """30 fps frames between the key poses, eased; returns times, rotations per bone and hips translations."""
    counts = sorted(keys)
    frames = int(counts[-1] * COUNT_S * FPS) + 1
    times, rots, hips = [], {b: [] for b in BONES}, []
    for f in range(frames):
        t = f / FPS
        c = min(t / COUNT_S, counts[-1])
        lo = max(k for k in counts if k <= c)
        hi = min((k for k in counts if k > c), default=lo)
        u = 0.0 if hi == lo else ease((c - lo) / (hi - lo))
        a, b = keys[lo], keys[hi]
        times.append(round(t, 5))
        for bone in BONES:
            rots[bone].append(slerp(a.get(bone, (0, 0, 0, 1)), b.get(bone, (0, 0, 0, 1)), u))
        ta, tb = a["hips_t"], b["hips_t"]
        rest = SKELETON["hips"][1]
        hips.append(tuple(r + x + (y - x) * u for r, x, y in zip(rest, ta, tb)))
    return times, rots, hips


# ---------------------------------------------------------------- glTF / GLB
def build_vrma(step: dict) -> bytes:
    times, rots, hips = sample(step["keys"])
    node_index = {b: i for i, b in enumerate(BONES)}
    nodes = []
    for bone in BONES:
        parent, t = SKELETON[bone]
        node = {"name": bone, "translation": list(t)}
        children = [node_index[c] for c, (p, _) in SKELETON.items() if p == bone]
        if children:
            node["children"] = children
        nodes.append(node)

    blob = bytearray()
    views, accessors = [], []

    def add(values: list, kind: str, comps: int, minmax: bool = False) -> int:
        while len(blob) % 4:
            blob.append(0)
        offset = len(blob)
        flat = [x for v in values for x in (v if isinstance(v, tuple) else (v,))]
        blob.extend(struct.pack(f"<{len(flat)}f", *flat))
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(flat) * 4})
        acc = {"bufferView": len(views) - 1, "componentType": 5126, "count": len(values), "type": kind}
        if minmax:
            acc["min"], acc["max"] = [min(flat)], [max(flat)]
        accessors.append(acc)
        return len(accessors) - 1

    time_acc = add(times, "SCALAR", 1, minmax=True)
    samplers, channels = [], []
    for bone in BONES:
        samplers.append({"input": time_acc, "output": add(rots[bone], "VEC4", 4), "interpolation": "LINEAR"})
        channels.append({"sampler": len(samplers) - 1, "target": {"node": node_index[bone], "path": "rotation"}})
    samplers.append({"input": time_acc, "output": add(hips, "VEC3", 3), "interpolation": "LINEAR"})
    channels.append({"sampler": len(samplers) - 1, "target": {"node": node_index["hips"], "path": "translation"}})
    while len(blob) % 4:
        blob.append(0)

    gltf = {
        "asset": {"version": "2.0", "generator": "okaeri make_moves.py"},
        "extensionsUsed": ["VRMC_vrm_animation"],
        "extensions": {"VRMC_vrm_animation": {"specVersion": "1.0", "humanoid": {
            "humanBones": {bone: {"node": node_index[bone]} for bone in BONES}}}},
        "scene": 0, "scenes": [{"nodes": [node_index["hips"]]}], "nodes": nodes,
        "buffers": [{"byteLength": len(blob)}], "bufferViews": views, "accessors": accessors,
        "animations": [{"name": step["id"], "samplers": samplers, "channels": channels}],
    }
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    body = struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(blob), b"BIN\x00") + bytes(blob)
    return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    for step in STEPS:
        data = build_vrma(step)
        (OUT / f"{step['id']}.vrma").write_bytes(data)
        manifest.append({"id": step["id"], "name": step["name"], "en": step["en"], "say": step["say"],
                         "file": f"/static/motions/{step['id']}.vrma", "counts": COUNTS,
                         "duration_ms": round(COUNTS * COUNT_S * 1000)})
        print(f"{step['id']:<9} {len(data) / 1024:6.1f} KB  {step['name']}")
    routines = {}
    by_id = {s["id"]: s for s in STEPS}
    for rid, step_ids in ROUTINES.items():
        data = build_vrma({"id": f"routine-{rid}", "keys": routine_keys(step_ids)})
        (OUT / f"routine-{rid}.vrma").write_bytes(data)
        step_ms = (LEAD_IN + COUNTS) * COUNT_S * 1000
        routines[rid] = {
            "file": f"/static/motions/routine-{rid}.vrma", "count_ms": round(COUNT_S * 1000), "lead_in": LEAD_IN,
            "counts": COUNTS, "duration_ms": round((len(step_ids) * (LEAD_IN + COUNTS) + 1) * COUNT_S * 1000),
            "steps": [{"id": sid, "name": by_id[sid]["name"], "en": by_id[sid]["en"], "say": by_id[sid]["say"],
                       "start_ms": round(i * step_ms), "go_ms": round(i * step_ms + LEAD_IN * COUNT_S * 1000),
                       "end_ms": round((i + 1) * step_ms)} for i, sid in enumerate(step_ids)],
        }
        print(f"routine-{rid:<6} {len(data) / 1024:6.1f} KB  {' → '.join(by_id[s]['name'] for s in step_ids)}")
    (OUT / "moves.json").write_text(json.dumps({"steps": manifest, "routines": routines}, ensure_ascii=False, indent=2) + "\n",
                                    encoding="utf-8")


if __name__ == "__main__":
    main()
