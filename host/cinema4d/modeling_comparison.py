EXTRA={
    "spline_lineup":"MCOMMAND_SPLINE_LINEUP",
    "spline_lineup_selected":"MCOMMAND_SPLINE_LINEUP",
    "spline_equallength":"MCOMMAND_SPLINE_EQUALLENGTH",
    "spline_equallength_selected":"MCOMMAND_SPLINE_EQUALLENGTH",
    "spline_equaldirection":"MCOMMAND_SPLINE_EQUALDIRECTION",
    "spline_equaldirection_selected":"MCOMMAND_SPLINE_EQUALDIRECTION",
    "spline_softinterpolation":"MCOMMAND_SPLINE_SOFTINTERPOLATION",
    "spline_reorder":"MCOMMAND_SPLINE_REORDER",
    "spline_breaksegment":"MCOMMAND_SPLINE_BREAKSEGMENT",
    "spline_joinsegment":"MCOMMAND_SPLINE_JOINSEGMENT",
    "spline_addpoint":"MCOMMAND_SPLINE_ADDPOINT",
    "spline_reverse":"MCOMMAND_SPLINE_REVERSE",
    "spline_moveup":"MCOMMAND_SPLINE_MOVEUP",
    "spline_movedown":"MCOMMAND_SPLINE_MOVEDOWN",
    "spline_hardinterpolation":"MCOMMAND_SPLINE_HARDINTERPOLATION",
    "spline_hardinterpolation_selected":"MCOMMAND_SPLINE_HARDINTERPOLATION",
    "break_phong":"MCOMMAND_BREAKPHONG",
    "clear_phong":"MCOMMAND_UNBREAKPHONG",
    "select_phong":"MCOMMAND_PHONGTOSELECTION",
    "hide":"MCOMMAND_HIDESELECTED",
    "isolate":"MCOMMAND_HIDEUNSELECTED",
    "invert_hidden":"MCOMMAND_HIDEINVERT",
    "reveal":"MCOMMAND_UNHIDE",

    "point_ring":"MCOMMAND_SELECTADJACENT",
    "mirror_points":"MCOMMAND_MIRRORSELECTION",
    "to_points":"MCOMMAND_SELECTPOLYTOPOINT",
    "convert_faces":"MCOMMAND_CONVERTSELECTION",
    "to_faces":"MCOMMAND_SELECTPOINTTOPOLY",
    "inner":"ID_MODELING_EXTRUDE_INNER_TOOL",
    "bevel":"ID_XBEVELTOOL",
    "edge_cut":"ID_MODELING_EDGECUT_TOOL",
    "loop":"ID_MODELING_LOOP_TOOL",
    "ring":"ID_MODELING_RING_TOOL",
    "center_weld":"ID_MODELING_WELD_TOOL",
    "split":"MCOMMAND_SPLIT",
    "join":"MCOMMAND_JOIN",
    "bridge":"ID_MODELING_BRIDGE_TOOL",
    "align":"MCOMMAND_ALIGNNORMALS",
    "optimize":"MCOMMAND_OPTIMIZE",
    "knife":"MCOMMAND_KNIFE",
    "plane":"ID_MODELING_KNIFE_PLANE",
    "path":"ID_MODELING_KNIFE_PATH",
    "untriangulate":"MCOMMAND_UNTRIANGULATE",
    "melt":"MCOMMAND_MELT",
    "remove_group":"ID_NGON_REMOVE_MENU",
    "mirror":"MCOMMAND_MIRROR",
    "automatic":"MCOMMAND_AUTOMATICUV",
    "pack":"MCOMMAND_PACKUVRASTERIZED",
    "unwrap":"MCOMMAND_UVUNWRAP",
    "relax":"MCOMMAND_UVWELDRELAX",
    "seam":"MCOMMAND_DISCONNECT",
    "cube":"MCOMMAND_MAKEEDITABLE",
    "bend0":"MCOMMAND_CURRENTSTATETOOBJECT",
}
SAMPLES=("bend0","bend1","boolean","symmetry","remesh")
EXTRA.update(dict.fromkeys(SAMPLES,EXTRA["bend0"]))
DETACHED={"cube","split","join",*SAMPLES}

class Comparison:
    """Pair one raw SDK run with each chosen licensed fixture."""
    def __init__(self,call,directory):
        self.call=call
        self.marker=directory/"compare.next"
        self.output=directory/"compare.result"
        self.timings={}
        self.pending=None

    def signal(self,label,item):
        with self.marker.open("x",encoding="ascii") as stream:
            stream.write(label)
        try:
            self.call("get_type",item)
        finally:
            self.marker.unlink()

    def check(self,label,item,elapsed):
        self.signal("read",item)
        if self.output.is_symlink() or self.output.stat().st_size>128:
            raise ValueError("invalid comparison artifact")
        case,ns,status=self.output.read_text(encoding="ascii").split()
        self.output.unlink()
        if case!=label or status!="matched" or not ns.isdecimal():
            raise RuntimeError(f"native comparison failed for {label} ({case}, {status})")
        self.timings[label]={"sdk_ns":int(ns),"mcp_ns":elapsed}

    def __call__(self,method,receiver,*args):
        from time import perf_counter_ns
        if self.pending:
            label,lease,elapsed=self.pending
            if method!="insert_object" or args[0]!=lease:
                raise RuntimeError("expected immediate insertion for "+label)
            result=self.call(method,receiver,*args)
            self.check(label,result["value"],elapsed)
            self.pending=None
            return result
        if method!="modeling_command":
            return self.call(method,receiver,*args)
        symbol,mode,_,_=args
        label=next((k for k,v in EXTRA.items() if v==symbol and k not in self.timings),None)
        if not label or (label=="bridge" and mode!="polygon"):
            return self.call(method,receiver,*args)
        self.signal(label,receiver)
        start=perf_counter_ns()
        result=self.call(method,receiver,*args)
        elapsed=perf_counter_ns()-start
        if label in DETACHED:
            self.pending=(label,result["value"],elapsed)
        else:
            self.check(label,receiver,elapsed)
        return result

    def finish(self):
        missing=EXTRA.keys()-self.timings.keys()
        if missing or self.pending:
            raise RuntimeError(f"incomplete comparisons {sorted(missing)}")
        return self.timings
