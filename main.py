#!/usr/bin/env python3
"""
Taxi Brousse 3D — Madagascar Highway Survival Game
Run: ./venv/bin/python main.py
"""

import math
import random
import sys
import os

from panda3d.core import (
    Vec3, Vec4, Mat3, Point3, NodePath,
    CollisionNode, CollisionSphere, CollisionBox,
    CollisionTraverser, CollisionHandlerEvent, CollisionHandlerPusher,
    DirectionalLight, AmbientLight,
    BitMask32, CardMaker, GeomNode,
    GeomVertexFormat, GeomVertexData, GeomVertexWriter, GeomVertexReader, GeomTriangles, Geom,
    Camera, OrthographicLens,
    TextNode,
    LPoint3f,
)
from direct.showbase.ShowBase import ShowBase
from direct.gui.OnscreenText import OnscreenText
from direct.gui.DirectGui import DirectWaitBar, DirectFrame, DirectButton
from direct.task import Task
import gltf


# ─── Constants ───────────────────────────────────────────────────────────────

STATE_PLAYING  = "playing"
STATE_GAMEOVER = "gameover"
STATE_VICTORY  = "victory"

# ── Coordonnées extraites de la géométrie réelle de autoroute.glb ──────────
# Road model: scale=0.1, pos=(31.76, 55.63, -0.15)  → world X(-40..40) Y(-64..64)
# Route principale (droite): X≈23   — seule route au sud, intersections au nord
# Intersection horizontale majeure: Y≈-25   (route transversale X≈-12..23)
# Routes secondaires dans la ville: X≈3, X≈-12, X≈-24

POINT_A = Vec3(23, -58, 0.3)   # accès sud sur la route principale réelle
POINT_B = Vec3(21,  50, 0.0)   # extremité nord de la route

ROAD_HALF_WIDTH = 3.5   # demi-largeur d'une voie (monde) ≈ une voie de circulation

# Route 1 — Route principale droite (X≈23, du sud au nord)
ROUTE_RIGHT = [
    Vec3(23, -58, 0),
    Vec3(23, -46, 0),
    Vec3(22, -25, 0),
    Vec3(22,   0, 0),
    Vec3(22,  25, 0),
    Vec3(22,  46, 0),
    Vec3(21,  50, 0),
]

# Route 2 — Déviation centre (passe par X≈3 après intersection Y≈-25)
ROUTE_CENTER = [
    Vec3(23, -58, 0),
    Vec3(22, -25, 0),   # intersection transversale
    Vec3( 3, -25, 0),   # virage à gauche sur rue transversale
    Vec3( 3,   0, 0),
    Vec3( 5,  15, 0),
    Vec3(15,  30, 0),
    Vec3(21,  50, 0),
]

# Route 3 — Détour gauche (évite les bandits sur route principale)
ROUTE_LEFT = [
    Vec3(23, -58, 0),
    Vec3(22, -25, 0),    # intersection transversale
    Vec3(-5, -25, 0),    # rue transversale vers gauche
    Vec3(-12, -10, 0),
    Vec3(-10,  10, 0),
    Vec3( -5,  30, 0),
    Vec3( 15,  45, 0),
    Vec3( 21,  50, 0),
]

ALL_ROUTES = [ROUTE_LEFT, ROUTE_CENTER, ROUTE_RIGHT]

# All interior waypoints (excluding start/end) for spawning
INTERIOR_WAYPOINTS = []
for _route in ALL_ROUTES:
    for _wp in _route[1:-1]:
        INTERIOR_WAYPOINTS.append(Vec3(_wp))

DAMAGE_COOLDOWN = 2.0  # seconds


# ─── Geometry Helper ─────────────────────────────────────────────────────────

def make_box_geom_node(name: str, w: float = 1.0, h: float = 2.0, d: float = 1.0):
    """Create a simple coloured box GeomNode (width X, height Z, depth Y)."""
    fmt   = GeomVertexFormat.getV3n3c4()
    vdata = GeomVertexData(name, fmt, Geom.UHStatic)

    v_writer = GeomVertexWriter(vdata, "vertex")
    n_writer = GeomVertexWriter(vdata, "normal")
    c_writer = GeomVertexWriter(vdata, "color")

    hw, hh, hd = w / 2, h / 2, d / 2

    corners = [
        (-hw, -hd, -hh), ( hw, -hd, -hh), ( hw,  hd, -hh), (-hw,  hd, -hh),
        (-hw, -hd,  hh), ( hw, -hd,  hh), ( hw,  hd,  hh), (-hw,  hd,  hh),
    ]
    faces = [
        ([0, 1, 2, 3], ( 0, -1,  0)),
        ([5, 4, 7, 6], ( 0,  1,  0)),
        ([4, 0, 3, 7], (-1,  0,  0)),
        ([1, 5, 6, 2], ( 1,  0,  0)),
        ([0, 4, 5, 1], ( 0,  0, -1)),
        ([3, 2, 6, 7], ( 0,  0,  1)),
    ]

    tris = GeomTriangles(Geom.UHStatic)
    idx  = 0
    for indices, nrm in faces:
        for i in indices:
            v_writer.addData3(*corners[i])
            n_writer.addData3(*nrm)
            c_writer.addData4(0.8, 0.5, 0.2, 1.0)
        tris.addVertices(idx, idx + 1, idx + 2)
        tris.addVertices(idx, idx + 2, idx + 3)
        idx += 4

    geom = Geom(vdata)
    geom.addPrimitive(tris)
    node = GeomNode(name)
    node.addGeom(geom)
    return node


# ─── Main Game Class ──────────────────────────────────────────────────────────

class TaxiBrousse(ShowBase):

    def __init__(self):
        super().__init__()

        self.setBackgroundColor(0.5, 0.7, 1.0, 1.0)
        self.disableMouse()

        # Key state
        self.keys = {
            "forward":  False,
            "backward": False,
            "left":     False,
            "right":    False,
        }

        # Player state
        self.hp           = 100
        self.max_hp       = 100
        self.speed        = 0.0
        self.state        = STATE_PLAYING
        self.damage_timer = 0.0   # global damage cooldown

        # Bandit / obstacle lists
        self.bandits   = []
        self.obstacles = []

        # Camera state
        self.cam_offset_angle = 0.0   # rotation offset around van (0=behind, 90=right, 180=front, -90=left)
        self.cam_distance     = 12.0  # distance from van (zoom control)
        self.minimap_film     = 150.0  # orthographic film size for minimap zoom

        # HUD element references (filled in setup_hud)
        self.health_bar     = None
        self.health_text    = None
        self.gameover_frame = None
        self.victory_frame  = None

        self._model_cache = {}  # path → NodePath (for instancing)

        self.setup_lights()
        self.setup_world()
        self.setup_van()
        self.setup_collisions()
        self.setup_bandits()
        self.setup_obstacles()
        self.setup_hud()
        self.setup_minimap()

        # ── Key bindings ──
        for key, action in [
            ("arrow_up",    "forward"),
            ("arrow_down",  "backward"),
            ("arrow_left",  "left"),
            ("arrow_right", "right"),
            ("w", "forward"),
            ("s", "backward"),
            ("a", "left"),
            ("d", "right"),
        ]:
            self.accept(key,          self.set_key, [action, True])
            self.accept(key + "-up",  self.set_key, [action, False])

        self.accept("r",      self.reset_game)
        self.accept("escape", sys.exit)

        # Zoom keys: = / + zoom in main camera; - zooms out
        self.accept("=",      self.zoom_main, [-3.0])
        self.accept("+",      self.zoom_main, [-3.0])
        self.accept("-",      self.zoom_main, [+3.0])

        self.taskMgr.add(self.update, "update")

    # ── Cached model loader ─────────────────────────────────────────────────

    def _load_model_cached(self, path: str) -> NodePath:
        """Load a GLTF model once; return a fresh copy each call."""
        if path not in self._model_cache:
            try:
                root = gltf.load_model(path)
                self._model_cache[path] = NodePath(root)
            except Exception as e:
                print(f"[WARN] {path} failed ({e}); using box fallback")
                self._model_cache[path] = None
        cached = self._model_cache[path]
        if cached is None:
            return None
        return NodePath(cached.node().copySubgraph())

    # ── Key helper ─────────────────────────────────────────────────────────

    def set_key(self, key: str, value: bool):
        self.keys[key] = value

    # ── Lights ─────────────────────────────────────────────────────────────

    def setup_lights(self):
        dlight = DirectionalLight("sun")
        dlight.setColor(Vec4(1.0, 0.95, 0.8, 1))
        dlnp = self.render.attachNewNode(dlight)
        dlnp.setHpr(-60, -45, 0)
        self.render.setLight(dlnp)

        alight = AmbientLight("ambient")
        alight.setColor(Vec4(0.4, 0.45, 0.5, 1))
        alnp = self.render.attachNewNode(alight)
        self.render.setLight(alnp)

    # ── World / Road ────────────────────────────────────────────────────────

    def setup_world(self):
        # Ground plane (flat green card)
        cm = CardMaker("ground")
        cm.setFrame(-300, 300, -300, 300)
        ground = self.render.attachNewNode(cm.generate())
        ground.setP(-90)           # lay flat
        ground.setPos(0, 0, -0.2)
        ground.setColor(0.25, 0.55, 0.18, 1)

        # Road model
        try:
            road_root = gltf.load_model("mymodel/autoroute.glb")
            self.road = NodePath(road_root)
            self.road.reparentTo(self.render)
        except Exception as e:
            print(f"[WARN] autoroute.glb failed ({e}); using grey card fallback")
            cm2 = CardMaker("road_fallback")
            cm2.setFrame(-15, 15, -200, 200)
            self.road = self.render.attachNewNode(cm2.generate())
            self.road.setP(-90)
            self.road.setColor(0.32, 0.32, 0.32, 1)

        self.road.setScale(0.1)
        # Center the model at origin: model_center * scale + offset = 0
        self.road.setPos(317.6 * 0.1, 556.3 * 0.1, -0.15)   # ≈ (31.76, 55.63, -0.15)

        self._build_road_markings()

    def _build_road_markings(self):
        """
        Filter ONLY the asphalt GeomNodes from autoroute.glb by name, build an
        occupancy grid from their vertices, detect boundary cells, then draw
        oriented red/white dashes running parallel to the actual road edges.

        Asphalt node names (identified from the GLB JSON header):
          Road__2773494_LOD0_local_Asphalt_Middle_0   (mat: local_Asphalt_Middle)
          Road__2773494_LOD0_local_Two_Lane_0          (mat: local_Two_Lane)
          Road__2773494_LOD0_local_Asphalt_Side_0     (mat: local_Asphalt_Side)
        """
        # Keywords present in the node name OR its parent name
        ASPHALT_KW = ("Asphalt_Middle", "Two_Lane", "Asphalt_Side")

        SAMPLE = 8      # sample every Nth vertex row (higher = faster, less precise)
        CELL   = 1.0    # grid cell side length in world units
        DASH_L = 0.82   # dash length along road edge (< CELL → natural gap between dashes)
        DASH_W = 0.26   # dash width across road
        MARK_Z = 0.04
        COLORS = [(0.95, 0.10, 0.10, 1.0), (1.00, 1.00, 1.00, 1.0)]  # red, white

        # ── 1. Collect asphalt-surface grid cells ─────────────────────────────
        road_cells = set()
        found_nodes = 0
        all_gn_names = []
        for gn_np in self.road.findAllMatches("**/+GeomNode"):
            all_gn_names.append(gn_np.getName())
            # Match by node name or parent node name
            path_str = gn_np.getName() + gn_np.getParent().getName()
            if not any(kw in path_str for kw in ASPHALT_KW):
                continue
            found_nodes += 1
            gn  = gn_np.node()
            mat = gn_np.getMat(self.render)
            for gi in range(gn.getNumGeoms()):
                vd = gn.getGeom(gi).getVertexData()
                n  = vd.getNumRows()
                if n == 0:
                    continue
                try:
                    rd = GeomVertexReader(vd, "vertex")
                except Exception:
                    continue
                for row in range(0, n, SAMPLE):
                    rd.setRow(row)
                    v  = rd.getData3()
                    wp = mat.xformPoint(v)
                    gx = int(math.floor(wp.x / CELL))
                    gy = int(math.floor(wp.y / CELL))
                    road_cells.add((gx, gy))

        print(f"[INFO] road_marks: {found_nodes} asphalt nodes, "
              f"{len(road_cells)} road cells")
        if found_nodes == 0:
            print(f"[DEBUG] All GeomNode names ({len(all_gn_names)}):")
            for nm in all_gn_names[:20]:
                print(f"  '{nm}'")
        if len(road_cells) < 20:
            print("[WARN] road_marks: too few cells — skipping markings")
            return

        # ── 2. Boundary detection: road cell with ≥1 non-road neighbour ──────
        DIRS = [(1,0),(-1,0),(0,1),(0,-1)]
        boundary = []
        for (gx, gy) in road_cells:
            out = [(dx, dy) for dx, dy in DIRS if (gx+dx, gy+dy) not in road_cells]
            if out:
                # Average outward direction (toward non-road)
                ox = sum(d[0] for d in out) / len(out)
                oy = sum(d[1] for d in out) / len(out)
                boundary.append((gx, gy, ox, oy))

        # Sort by position so alternating colours form clean runs along each edge
        boundary.sort(key=lambda c: (c[1], c[0]))
        print(f"[INFO] road_marks: {len(boundary)} boundary cells → drawing dashes")

        # ── 3. Build geometry — each dash runs parallel to the road edge ──────
        fmt  = GeomVertexFormat.getV3n3c4()
        vd2  = GeomVertexData("road_marks", fmt, Geom.UHStatic)
        v_wr = GeomVertexWriter(vd2, "vertex")
        n_wr = GeomVertexWriter(vd2, "normal")
        c_wr = GeomVertexWriter(vd2, "color")
        tris = GeomTriangles(Geom.UHStatic)
        vi   = 0

        for idx, (gx, gy, ox, oy) in enumerate(boundary):
            # Normalise outward vector
            o_len = math.sqrt(ox * ox + oy * oy)
            if o_len < 1e-9:
                continue
            ox /= o_len;  oy /= o_len
            # Dash direction = 90° rotation of the outward vector → runs along edge
            dx = -oy;  dy = ox

            # World-space centre of this grid cell
            cx = (gx + 0.5) * CELL
            cy = (gy + 0.5) * CELL

            hl = DASH_L / 2;  hw = DASH_W / 2

            # Four CCW corners (from above → normal +Z)
            corners = [
                (cx + dx*hl + ox*hw, cy + dy*hl + oy*hw),
                (cx - dx*hl + ox*hw, cy - dy*hl + oy*hw),
                (cx - dx*hl - ox*hw, cy - dy*hl - oy*hw),
                (cx + dx*hl - ox*hw, cy + dy*hl - oy*hw),
            ]
            col = COLORS[idx % 2]
            for px, py in corners:
                v_wr.addData3(px, py, MARK_Z)
                n_wr.addData3(0.0, 0.0, 1.0)
                c_wr.addData4(*col)

            tris.addVertices(vi, vi+1, vi+2)
            tris.addVertices(vi, vi+2, vi+3)
            vi += 4

        geom = Geom(vd2)
        geom.addPrimitive(tris)
        mn   = GeomNode("road_markings")
        mn.addGeom(geom)
        mnp  = self.render.attachNewNode(mn)
        mnp.setLightOff()
        mnp.setTwoSided(True)

    # ── Van ─────────────────────────────────────────────────────────────────

    def setup_van(self):
        # Controller node: owns position & heading used by all game logic
        self.van = self.render.attachNewNode("van_ctrl")
        self.van.setPos(POINT_A)
        self.van.setH(0)

        # Visual model: child of controller so it follows automatically.
        # H=180 flips the model so its front aligns with the +Y movement direction.
        try:
            van_root = gltf.load_model("mymodel/van.glb")
            van_visual = self.van.attachNewNode(van_root)
        except Exception as e:
            print(f"[WARN] van.glb failed ({e}); using box fallback")
            box_node = make_box_geom_node("van_box", 3, 2.5, 6)
            van_visual = self.van.attachNewNode(box_node)
            van_visual.setColor(0.9, 0.7, 0.1, 1)

        van_visual.setScale(0.004)
        van_visual.setH(180)

    # ── Collisions ──────────────────────────────────────────────────────────

    def setup_collisions(self):
        self.cTrav = CollisionTraverser("main")
        # self.cTrav.showCollisions(self.render)  # uncomment to debug collisions

        # Van collision sphere (attached to render so van's scale(0.003) doesn't shrink it)
        van_col_node = CollisionNode("van_world")
        van_col_node.addSolid(CollisionSphere(0, 0, 0, 1.2))  # ≈ demi-largeur du van
        van_col_node.setFromCollideMask(BitMask32.bit(1) | BitMask32.bit(2))
        van_col_node.setIntoCollideMask(BitMask32.allOff())
        self.van_col_np = self.render.attachNewNode(van_col_node)

        # Event handler — fires when van sphere overlaps an "into" solid
        self.col_event = CollisionHandlerEvent()
        self.col_event.addInPattern("van_world-into-%in")

        self.cTrav.addCollider(self.van_col_np, self.col_event)

        self.accept("van_world-into-wall",     self.on_hit_wall)
        self.accept("van_world-into-obstacle", self.on_hit_obstacle)
        self.accept("van_world-into-bandit",   self.on_hit_bandit)

        # Build road-edge walls
        self._build_road_walls()

    def _build_road_walls(self):
        """Place CollisionBox walls on both sides of every road segment."""
        for route in ALL_ROUTES:
            for i in range(len(route) - 1):
                self._make_wall_pair(route[i], route[i + 1],
                                     f"seg_{i}_{id(route)}")

    def _make_wall_pair(self, a: Vec3, b: Vec3, tag: str):
        seg = b - a
        length = seg.length()
        if length < 0.001:
            return
        seg_dir = seg / length
        # Perpendicular in XY plane
        perp = Vec3(-seg_dir.y, seg_dir.x, 0)

        mid           = (a + b) * 0.5
        wall_h        = 3.0
        wall_thickness = 0.5

        for side in (-1, 1):
            centre = mid + perp * side * (ROAD_HALF_WIDTH + wall_thickness * 0.5)
            hx = wall_thickness * 0.5
            hy = length * 0.5
            hz = wall_h * 0.5
            box = CollisionBox(Point3(-hx, -hy, -hz), Point3(hx, hy, hz))

            cn = CollisionNode("wall")
            cn.addSolid(box)
            cn.setFromCollideMask(BitMask32.allOff())
            cn.setIntoCollideMask(BitMask32.bit(1))

            wall_np = self.render.attachNewNode(cn)
            wall_np.setPos(centre)
            # Rotate so wall's Y axis aligns with segment direction
            angle = math.degrees(math.atan2(seg_dir.x, seg_dir.y))
            wall_np.setH(angle)

    # ── Collision callbacks ─────────────────────────────────────────────────

    def on_hit_wall(self, entry):
        self.handle_damage(10, "wall")

    def on_hit_obstacle(self, entry):
        self.handle_damage(10, "obstacle")

    def on_hit_bandit(self, entry):
        self.handle_damage(20, "bandit")

    # ── Bandits ─────────────────────────────────────────────────────────────

    def setup_bandits(self):
        # Scales calculated: person ≈ 2 world units tall on 3.5u-wide lane
        # thief1 radius=197  → scale=0.005 → ≈2u tall
        # thief2 radius=932  → scale=0.001 → ≈1.8u tall
        # thief_rw radius=1.27 → scale=0.8  → ≈2u tall
        bandit_models = [
            ("mymodel/thief1.glb",             0.005),
            ("mymodel/thief2.glb",             0.001),
            ("mymodel/thief_reversed_walk.glb", 0.8),
        ]
        num_bandits = 5

        for i in range(num_bandits):
            model_path, scale = bandit_models[i % len(bandit_models)]
            b_np = self._load_model_cached(model_path)
            if b_np is None:
                box_node = make_box_geom_node("bandit_box", 1.5, 3, 1.5)
                b_np = self.render.attachNewNode(box_node)
                b_np.setColor(0.8, 0.1, 0.1, 1)
            else:
                b_np.reparentTo(self.render)

            b_np.setScale(scale)

            # Pick two random interior waypoints
            wps = random.sample(INTERIOR_WAYPOINTS,
                                min(2, len(INTERIOR_WAYPOINTS)))
            if len(wps) < 2:
                wps = INTERIOR_WAYPOINTS[:2]

            # Petit écart aléatoire pour ne pas empiler les bandits
            patrol_a = Vec3(wps[0].x + random.uniform(-1.5, 1.5),
                            wps[0].y + random.uniform(-3, 3), 0)
            patrol_b = Vec3(wps[1].x + random.uniform(-1.5, 1.5),
                            wps[1].y + random.uniform(-3, 3), 0)

            b_np.setPos(Vec3(patrol_a.x, patrol_a.y, 0.0))

            # Attach collision sphere in WORLD space (render-parented)
            # so it isn't affected by b_np's scale
            bcn = CollisionNode("bandit")
            bcn.addSolid(CollisionSphere(0, 0, 0, 1.0))  # monde: ≈ silhouette humaine
            bcn.setFromCollideMask(BitMask32.allOff())
            bcn.setIntoCollideMask(BitMask32.bit(2))
            b_col = self.render.attachNewNode(bcn)

            self.bandits.append({
                "node":         b_np,
                "col":          b_col,    # world-space collision node
                "patrol_a":     patrol_a,
                "patrol_b":     patrol_b,
                "direction":    1,
                "speed":        3.0 + random.uniform(0, 2),
                "is_attacking": False,
            })

    # ── Obstacles ───────────────────────────────────────────────────────────

    def setup_obstacles(self):
        # stone radius=2.19 → scale 0.4 → world r≈0.9u (bloc de route)
        # stone_rockpart6 radius=9.63 → scale 0.12 → world r≈1.2u (gros rocher)
        stone_models = [
            ("mymodel/stone.glb",           0.4),
            ("mymodel/stone_rockpart6.glb", 0.12),
        ]
        num_obstacles = 8

        # Gather segment mid-points away from start/end
        segment_mids = []
        for route in ALL_ROUTES:
            for i in range(len(route) - 1):
                a   = route[i]
                b   = route[i + 1]
                mid = (a + b) * 0.5
                if (abs(mid.y - POINT_A.y) > 30 and
                        abs(mid.y - POINT_B.y) > 30):
                    segment_mids.append((a, b))

        placed   = 0
        attempts = 0
        while placed < num_obstacles and attempts < 300:
            attempts += 1
            if not segment_mids:
                break
            seg_a, seg_b = random.choice(segment_mids)
            t   = random.uniform(0.15, 0.85)
            pos = seg_a + (seg_b - seg_a) * t

            # Exclude areas too close to A or B
            if (abs(pos.y - POINT_A.y) < 30 or
                    abs(pos.y - POINT_B.y) < 30):
                continue

            model_path, base_scale = random.choice(stone_models)
            scale = base_scale * random.uniform(0.8, 1.4)

            s_np = self._load_model_cached(model_path)
            if s_np is None:
                cm = CardMaker("stone_fallback")
                cm.setFrame(-1.5, 1.5, -1.5, 1.5)
                s_np = self.render.attachNewNode(cm.generate())
                s_np.setColor(0.5, 0.45, 0.38, 1)
                s_np.setBillboardPointEye()
            else:
                s_np.reparentTo(self.render)

            s_np.setScale(scale)
            # Obstacle centré sur le segment de route (petit décalage latéral max ±1.5u)
            s_np.setPos(pos.x + random.uniform(-1.5, 1.5), pos.y, 0)
            s_np.setH(random.uniform(0, 360))

            ocn = CollisionNode("obstacle")
            ocn.addSolid(CollisionSphere(0, 0, 0, 0.9))  # monde: rocher de taille route
            ocn.setFromCollideMask(BitMask32.allOff())
            ocn.setIntoCollideMask(BitMask32.bit(1))
            s_np.attachNewNode(ocn)

            self.obstacles.append(s_np)
            placed += 1

    # ── HUD ─────────────────────────────────────────────────────────────────

    def setup_hud(self):
        # Semi-transparent background strip
        self.hud_frame = DirectFrame(
            frameColor=(0, 0, 0, 0.45),
            frameSize=(-0.40, 0.40, -0.065, 0.065),
            pos=(-1.0, 0, 0.88),
            parent=self.aspect2d,
        )

        self.health_bar = DirectWaitBar(
            text="",
            value=100,
            range=100,
            pos=(-1.0, 0, 0.88),
            frameSize=(-0.36, 0.36, -0.042, 0.042),
            barColor=(0.1, 0.85, 0.1, 1),
            frameColor=(0.2, 0.2, 0.2, 1),
            parent=self.aspect2d,
        )

        self.health_text = OnscreenText(
            text="Santé: 100%",
            pos=(-1.0, 0.82),
            scale=0.050,
            fg=(1, 1, 1, 1),
            shadow=(0, 0, 0, 0.8),
            align=TextNode.ACenter,
            parent=self.aspect2d,
        )

        self.instruction_text = OnscreenText(
            text="Flèches: conduire | Évitez les bandits!   [R] Restart   [ESC] Quitter",
            pos=(0, -0.95),
            scale=0.042,
            fg=(1, 1, 0.7, 1),
            shadow=(0, 0, 0, 0.9),
            align=TextNode.ACenter,
            parent=self.aspect2d,
        )

        # ── Game Over overlay (hidden initially) ──
        self.gameover_frame = DirectFrame(
            frameColor=(0.08, 0, 0, 0.88),
            frameSize=(-0.95, 0.95, -0.38, 0.38),
            pos=(0, 0, 0),
            parent=self.aspect2d,
        )
        OnscreenText(
            text="GAME OVER",
            pos=(0, 0.18),
            scale=0.13,
            fg=(1, 0.1, 0.1, 1),
            shadow=(0, 0, 0, 1),
            align=TextNode.ACenter,
            parent=self.gameover_frame,
        )
        OnscreenText(
            text="Vous avez été volé!",
            pos=(0, 0.04),
            scale=0.072,
            fg=(1, 0.6, 0.6, 1),
            align=TextNode.ACenter,
            parent=self.gameover_frame,
        )
        OnscreenText(
            text="Appuyez sur [R] pour recommencer",
            pos=(0, -0.16),
            scale=0.056,
            fg=(1, 1, 1, 1),
            align=TextNode.ACenter,
            parent=self.gameover_frame,
        )
        self.gameover_frame.hide()

        # ── Victory overlay (hidden initially) ──
        self.victory_frame = DirectFrame(
            frameColor=(0, 0.08, 0, 0.88),
            frameSize=(-0.95, 0.95, -0.38, 0.38),
            pos=(0, 0, 0),
            parent=self.aspect2d,
        )
        OnscreenText(
            text="BRAVO!",
            pos=(0, 0.18),
            scale=0.14,
            fg=(0.1, 1, 0.1, 1),
            shadow=(0, 0, 0, 1),
            align=TextNode.ACenter,
            parent=self.victory_frame,
        )
        OnscreenText(
            text="Arrivé à destination!",
            pos=(0, 0.04),
            scale=0.072,
            fg=(0.6, 1, 0.6, 1),
            align=TextNode.ACenter,
            parent=self.victory_frame,
        )
        OnscreenText(
            text="Appuyez sur [R] pour recommencer",
            pos=(0, -0.16),
            scale=0.056,
            fg=(1, 1, 1, 1),
            align=TextNode.ACenter,
            parent=self.victory_frame,
        )
        self.victory_frame.hide()

        # ── Camera view buttons (left side) ──────────────────────────────────
        view_btn_kw = dict(
            scale=0.056,
            frameColor=(0.08, 0.10, 0.18, 0.88),
            text_fg=(0.9, 0.95, 1.0, 1),
            rolloverSound=None,
            clickSound=None,
            relief=1,
            parent=self.aspect2d,
        )
        view_entries = [
            ("Suivi Auto",   0.0),
            ("Vue Arriere",  180.0),
            ("Vue Gauche",  -90.0),
            ("Vue Droite",   90.0),
        ]
        for row, (label, offset) in enumerate(view_entries):
            DirectButton(
                text=label,
                command=self.set_cam_view,
                extraArgs=[offset],
                pos=(-1.42, 0, 0.22 - row * 0.13),
                **view_btn_kw,
            )

        # ── Minimap rotation buttons (bottom-right) ───────────────────────────
        rot_btn_kw = dict(
            scale=0.052,
            frameColor=(0.10, 0.08, 0.18, 0.88),
            text_fg=(1.0, 0.95, 0.7, 1),
            rolloverSound=None,
            clickSound=None,
            relief=1,
            parent=self.aspect2d,
        )
        rot_entries = [
            ("Carte +20",   20.0),
            ("Carte +45",   45.0),
            ("Carte +90",   90.0),
            ("Carte +180", 180.0),
        ]
        for row, (label, angle) in enumerate(rot_entries):
            DirectButton(
                text=label,
                command=self.rotate_minimap,
                extraArgs=[angle],
                pos=(1.38, 0, -0.56 - row * 0.12),
                **rot_btn_kw,
            )

        # ── Zoom buttons (below rotation buttons) ─────────────────────────────
        zoom_btn_kw = dict(
            scale=0.052,
            frameColor=(0.08, 0.14, 0.10, 0.88),
            text_fg=(0.7, 1.0, 0.8, 1),
            rolloverSound=None,
            clickSound=None,
            relief=1,
            parent=self.aspect2d,
        )
        zoom_entries = [
            ("Carte Z+",  -30.0, self.zoom_minimap),  # minimap zoom in
            ("Carte Z-",  +30.0, self.zoom_minimap),  # minimap zoom out
            ("Vue  Z+",   -3.0,  self.zoom_main),     # main camera zoom in
            ("Vue  Z-",   +3.0,  self.zoom_main),     # main camera zoom out
        ]
        base_z = -0.56 - len(rot_entries) * 0.12 - 0.05
        for row, (label, delta, cmd) in enumerate(zoom_entries):
            DirectButton(
                text=label,
                command=cmd,
                extraArgs=[delta],
                pos=(1.38, 0, base_z - row * 0.12),
                **zoom_btn_kw,
            )

    # ── Minimap ─────────────────────────────────────────────────────────────

    def setup_minimap(self):
        # Top-right display region
        dr = self.win.makeDisplayRegion(0.75, 1.0, 0.75, 1.0)
        dr.setSort(20)
        dr.setClearColor(Vec4(0.08, 0.08, 0.14, 1))
        dr.setClearColorActive(True)
        dr.setClearDepthActive(True)

        mini_cam_node = Camera("minimap_cam")
        lens = OrthographicLens()
        # Film couvre la zone de jeu : X(-40..40)=80u, Y(-64..64)=128u → 150×150
        lens.setFilmSize(150, 150)
        lens.setNearFar(1, 250)
        mini_cam_node.setLens(lens)

        self.mini_cam_np = self.render.attachNewNode(mini_cam_node)
        # Centré sur le milieu de la route (X≈22, Y≈-4)
        self.mini_cam_np.setPos(10, -4, 200)
        self.mini_cam_np.setP(-90)

        dr.setCamera(self.mini_cam_np)

    # ── Main Update Loop ────────────────────────────────────────────────────

    def update(self, task):
        if self.state != STATE_PLAYING:
            return Task.cont

        dt = min(globalClock.getDt(), 0.1)  # clamp to avoid huge jumps

        self._update_van(dt)
        self._update_collision_sphere()
        self._update_bandits(dt)
        self._tick_cooldowns(dt)

        self.cTrav.traverse(self.render)

        self.update_camera()
        self.check_victory()

        return Task.cont

    # ── Van movement ────────────────────────────────────────────────────────

    def _update_van(self, dt: float):
        max_speed    = 14.0
        acceleration = 28.0
        friction     = 0.85
        turn_rate    = 95.0  # degrees/sec

        if self.keys["forward"]:
            self.speed += acceleration * dt
        elif self.keys["backward"]:
            self.speed -= acceleration * dt
        else:
            # Friction (framerate-independent exponential decay)
            self.speed *= (friction ** (dt * 60))
            if abs(self.speed) < 0.05:
                self.speed = 0.0

        self.speed = max(-max_speed * 0.5, min(max_speed, self.speed))

        # Steering only effective while moving
        if abs(self.speed) > 0.1:
            turn_dir = 0
            if self.keys["left"]:
                turn_dir = 1
            elif self.keys["right"]:
                turn_dir = -1
            self.van.setH(self.van.getH() + turn_dir * turn_rate * dt)

        # Van forward axis is +Y in model space → compute world forward from heading
        h_rad = math.radians(self.van.getH())
        fwd   = Vec3(-math.sin(h_rad), math.cos(h_rad), 0)
        new_pos = self.van.getPos() + fwd * self.speed * dt
        new_pos.z = 0.5
        self.van.setPos(new_pos)

    def _update_collision_sphere(self):
        """Sync world-space collision sphere to van's position."""
        self.van_col_np.setPos(self.van.getPos())

    def _tick_cooldowns(self, dt: float):
        self.damage_timer = max(0.0, self.damage_timer - dt)

    # ── Bandit AI ───────────────────────────────────────────────────────────

    def _update_bandits(self, dt: float):
        van_pos = self.van.getPos()

        for b in self.bandits:
            b_np  = b["node"]
            b_pos = b_np.getPos()
            dist  = (van_pos - b_pos).length()

            if dist < 8.0:
                b["is_attacking"] = True
                target = van_pos
            else:
                b["is_attacking"] = False
                target = b["patrol_b"] if b["direction"] == 1 else b["patrol_a"]

            move_vec = target - b_pos
            move_vec.z = 0
            m_len = move_vec.length()

            if m_len > 0.5:
                move_dir = move_vec / m_len
                new_pos = b_pos + move_dir * b["speed"] * dt
                new_pos.z = 0.0   # keep bandits on road surface
                b_np.setPos(new_pos)
                b["col"].setPos(new_pos)   # sync world-space collision
                angle = math.degrees(math.atan2(-move_dir.x, move_dir.y))
                b_np.setH(angle)
            else:
                if not b["is_attacking"]:
                    b["direction"] *= -1

    # ── Camera ──────────────────────────────────────────────────────────────

    def update_camera(self):
        van_pos  = self.van.getPos()
        total_h  = self.van.getH() + self.cam_offset_angle
        mat      = Mat3.rotateMat(total_h, Vec3.up())
        d        = self.cam_distance
        # Maintain ~30° pitch: height = distance * 0.58
        cam_offset = mat.xformVec(Vec3(0, -d, d * 0.58))
        self.camera.setPos(van_pos + cam_offset)
        self.camera.lookAt(van_pos + Vec3(0, 0, 1.5))

    # ── Camera controls ─────────────────────────────────────────────────────

    def rotate_minimap(self, angle: float):
        """Rotate the top-down minimap view by `angle` degrees."""
        self.mini_cam_np.setH(self.mini_cam_np.getH() + angle)

    def set_cam_view(self, offset: float):
        """Set camera position around van: 0=behind, 90=right, 180=front, -90=left."""
        self.cam_offset_angle = offset

    def zoom_main(self, delta: float):
        """Zoom main camera in (delta<0) or out (delta>0) by changing chase distance."""
        self.cam_distance = max(5.0, min(35.0, self.cam_distance + delta))

    def zoom_minimap(self, delta: float):
        """Zoom minimap in (delta<0) or out (delta>0) by changing film size."""
        self.minimap_film = max(40.0, min(400.0, self.minimap_film + delta))
        self.mini_cam_np.node().getLens().setFilmSize(self.minimap_film, self.minimap_film)

    # ── Victory / Damage ────────────────────────────────────────────────────

    def check_victory(self):
        dist = (self.van.getPos() - POINT_B).length()
        if dist < 5.0:
            self.victory()

    def handle_damage(self, amount: int, source: str):
        if self.damage_timer > 0:
            return
        self.damage_timer = DAMAGE_COOLDOWN
        self.hp = max(0, self.hp - amount)
        self._update_hud()
        if self.hp <= 0:
            self.game_over()

    def _update_hud(self):
        pct   = int(self.hp / self.max_hp * 100)
        ratio = self.hp / self.max_hp
        self.health_bar["value"] = self.hp
        self.health_text.setText(f"Santé: {pct}%")
        # Colour: green (full) → red (empty)
        self.health_bar["barColor"] = (1.0 - ratio, ratio * 0.85, 0.1, 1)

    # ── End states ──────────────────────────────────────────────────────────

    def game_over(self):
        self.state = STATE_GAMEOVER
        self.speed = 0.0
        self.keys  = {k: False for k in self.keys}
        self.gameover_frame.show()

    def victory(self):
        self.state = STATE_VICTORY
        self.speed = 0.0
        self.keys  = {k: False for k in self.keys}
        self.victory_frame.show()

    # ── Restart ─────────────────────────────────────────────────────────────

    def reset_game(self):
        # Reset van
        self.van.setPos(POINT_A)
        self.van.setH(0)
        self.speed        = 0.0
        self.cam_offset_angle = 0.0
        self.cam_distance = 12.0

        # Reset game state
        self.hp           = self.max_hp
        self.damage_timer = 0.0
        self.state        = STATE_PLAYING
        self.keys         = {k: False for k in self.keys}

        # Update HUD
        self._update_hud()
        self.gameover_frame.hide()
        self.victory_frame.hide()

        # Reset bandits to patrol start (z=0 = road surface)
        for b in self.bandits:
            start = Vec3(b["patrol_a"].x, b["patrol_a"].y, 0.0)
            b["node"].setPos(start)
            b["col"].setPos(start)
            b["direction"]    = 1
            b["is_attacking"] = False


# ─── Entry Point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Resolve relative model paths regardless of CWD at launch
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    game = TaxiBrousse()
    game.run()
