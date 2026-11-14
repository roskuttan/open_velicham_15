"""Tiny STEP (AP214) writer for simple coloured solids: boxes and N-gon prisms (cylinders).

Writes ADVANCED_BREP solids with planar faces plus surface colours, which KiCad's 3D viewer,
`kicad-cli pcb render` and the STEP exporter (OpenCASCADE) all read. Coordinates are KiCad
3D-model coordinates in mm: x right, y UP (= footprint -y), z up from the board surface.
"""
import math


def _f(v):
    return "%.6f" % v


class Step:
    def __init__(self, name):
        self.name = name
        self.ents = []
        self.solids = []

    def e(self, s):
        self.ents.append(s)
        return len(self.ents)

    def pt(self, p):
        return self.e("CARTESIAN_POINT('',(%s))" % ",".join(_f(c) for c in p))

    def dr(self, v):
        n = math.sqrt(sum(c * c for c in v))
        return self.e("DIRECTION('',(%s))" % ",".join(_f(c / n) for c in v))

    def axis(self, o, z, x):
        return self.e("AXIS2_PLACEMENT_3D('',#%d,#%d,#%d)" % (self.pt(o), self.dr(z), self.dr(x)))

    # ------------------------------------------------------------------ solids
    def solid(self, verts, faces, rgb):
        """verts: [(x,y,z)], faces: vertex-index loops, counter-clockwise seen from outside."""
        vp = [self.e("VERTEX_POINT('',#%d)" % self.pt(v)) for v in verts]
        edges = {}

        def oedge(i, j):
            k = (min(i, j), max(i, j))
            if k not in edges:
                a, b = k
                d = [verts[b][c] - verts[a][c] for c in range(3)]
                L = math.sqrt(sum(c * c for c in d))
                vec = self.e("VECTOR('',#%d,%s)" % (self.dr(d), _f(L)))
                line = self.e("LINE('',#%d,#%d)" % (self.pt(verts[a]), vec))
                edges[k] = self.e("EDGE_CURVE('',#%d,#%d,#%d,.T.)" % (vp[a], vp[b], line))
            return self.e("ORIENTED_EDGE('',*,*,#%d,%s)" % (edges[k], ".T." if (i, j) == k else ".F."))

        fids = []
        for f in faces:
            oes = [oedge(f[k], f[(k + 1) % len(f)]) for k in range(len(f))]
            loop = self.e("EDGE_LOOP('',(%s))" % ",".join("#%d" % o for o in oes))
            bound = self.e("FACE_OUTER_BOUND('',#%d,.T.)" % loop)
            # Newell normal (outward for a CCW loop) and a reference direction in the face plane
            n = [0.0, 0.0, 0.0]
            for k in range(len(f)):
                p, q = verts[f[k]], verts[f[(k + 1) % len(f)]]
                n[0] += (p[1] - q[1]) * (p[2] + q[2])
                n[1] += (p[2] - q[2]) * (p[0] + q[0])
                n[2] += (p[0] - q[0]) * (p[1] + q[1])
            x = [verts[f[1]][c] - verts[f[0]][c] for c in range(3)]
            plane = self.e("PLANE('',#%d)" % self.axis(verts[f[0]], n, x))
            fids.append(self.e("ADVANCED_FACE('',(#%d),#%d,.T.)" % (bound, plane)))
        shell = self.e("CLOSED_SHELL('',(%s))" % ",".join("#%d" % i for i in fids))
        brep = self.e("MANIFOLD_SOLID_BREP('%s',#%d)" % (self.name, shell))
        self.solids.append((brep, rgb))

    def prism(self, poly, z0, z1, rgb, axis="z"):
        """Extrude a CCW polygon [(u, v)] from w = z0 to z1 along `axis`.
        axis z: (x, y, z) = (u, v, w); axis x: (w, u, v); axis y: (v, w, u)  (cyclic: keeps orientation)."""
        n = len(poly)
        m = {"z": lambda u, v, w: (u, v, w), "x": lambda u, v, w: (w, u, v), "y": lambda u, v, w: (v, w, u)}[axis]
        verts = [m(x, y, z0) for x, y in poly] + [m(x, y, z1) for x, y in poly]
        faces = [list(range(n - 1, -1, -1)), list(range(n, 2 * n))]
        faces += [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
        self.solid(verts, faces, rgb)

    def box(self, x0, x1, y0, y1, z0, z1, rgb):
        x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        self.prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, rgb)

    def cyl(self, cx, cy, r, z0, z1, rgb, n=32):
        self.prism([(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n))
                    for k in range(n)], z0, z1, rgb)

    def cyl_y(self, cx, cz, r, y0, y1, rgb, n=32):
        """Cylinder lying along y (axis at x = cx, z = cz)."""
        self.prism([(cz + r * math.cos(2 * math.pi * k / n), cx + r * math.sin(2 * math.pi * k / n))
                    for k in range(n)], min(y0, y1), max(y0, y1), rgb, axis="y")

    def cyl_x(self, cy, cz, r, x0, x1, rgb, n=32):
        """Cylinder lying along x (axis at y = cy, z = cz)."""
        self.prism([(cy + r * math.cos(2 * math.pi * k / n), cz + r * math.sin(2 * math.pi * k / n))
                    for k in range(n)], min(x0, x1), max(x0, x1), rgb, axis="x")

    # ------------------------------------------------------------------ file
    def write(self, path):
        hdr = []
        E = self.e
        ctx_app = E("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")
        E("APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#%d)" % ctx_app)
        pc = E("PRODUCT_CONTEXT('',#%d,'mechanical')" % ctx_app)
        prod = E("PRODUCT('%s','%s','',(#%d))" % (self.name, self.name, pc))
        E("PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,(#%d))" % prod)
        pdf = E("PRODUCT_DEFINITION_FORMATION('','',#%d)" % prod)
        pdc = E("PRODUCT_DEFINITION_CONTEXT('part definition',#%d,'design')" % ctx_app)
        pd = E("PRODUCT_DEFINITION('design','',#%d,#%d)" % (pdf, pdc))
        pds = E("PRODUCT_DEFINITION_SHAPE('','',#%d)" % pd)
        lu = E("( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) )")
        au = E("( NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.) )")
        su = E("( NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT() )")
        unc = E("UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-07),#%d,'distance_accuracy_value',"
                "'confusion accuracy')" % lu)
        ctx = E("( GEOMETRIC_REPRESENTATION_CONTEXT(3) GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#%d)) "
                "GLOBAL_UNIT_ASSIGNED_CONTEXT((#%d,#%d,#%d)) REPRESENTATION_CONTEXT('Context #1',"
                "'3D Context with UNIT and UNCERTAINTY') )" % (unc, lu, au, su))
        ax = self.axis((0, 0, 0), (0, 0, 1), (1, 0, 0))
        rep = E("ADVANCED_BREP_SHAPE_REPRESENTATION('',(#%d,%s),#%d)"
                % (ax, ",".join("#%d" % b for b, _ in self.solids), ctx))
        E("SHAPE_DEFINITION_REPRESENTATION(#%d,#%d)" % (pds, rep))
        styled = []
        for brep, (r, g, b) in self.solids:
            col = E("COLOUR_RGB('',%s,%s,%s)" % (_f(r), _f(g), _f(b)))
            fasc = E("FILL_AREA_STYLE_COLOUR('',#%d)" % col)
            fas = E("FILL_AREA_STYLE('',(#%d))" % fasc)
            ssfa = E("SURFACE_STYLE_FILL_AREA(#%d)" % fas)
            sss = E("SURFACE_SIDE_STYLE('',(#%d))" % ssfa)
            ssu = E("SURFACE_STYLE_USAGE(.BOTH.,#%d)" % sss)
            psa = E("PRESENTATION_STYLE_ASSIGNMENT((#%d))" % ssu)
            styled.append(E("STYLED_ITEM('color',(#%d),#%d)" % (psa, brep)))
        E("MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',(%s),#%d)"
          % (",".join("#%d" % s for s in styled), ctx))
        out = ["ISO-10303-21;", "HEADER;",
               "FILE_DESCRIPTION(('Open Vettam rev B generated model'),'2;1');",
               "FILE_NAME('%s.step','2026-11-07T00:00:00',('Open Vettam'),(''),'stepgen.py','','');" % self.name,
               "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));", "ENDSEC;", "DATA;"]
        out += ["#%d = %s;" % (i + 1, s) for i, s in enumerate(self.ents)]
        out += ["ENDSEC;", "END-ISO-10303-21;"]
        with open(path, "w", newline="\n") as f:
            f.write("\n".join(out) + "\n")
