"""Fixed public failure labels; never publish arbitrary SDK exception text."""
GEOMETRY_STAGES = frozenset((
    'mesh_allocation_membership', 'mesh_dimensions', 'mesh_writable_arrays',
    'mesh_geometry_readback', 'mesh_adoption', 'mesh_detached_hierarchy',
    'mesh_detached_transform', 'mesh_detached_shape', 'mesh_detached_tags',
    'mesh_snapshot_geometry', 'mesh_snapshot_tags', 'mesh_snapshot_topology',
))
WEIGHT_STAGES = frozenset((
    'weight_bind_call', 'weight_bind_readback', 'weight_bind_scene',
    'weight_set_map', 'weight_scope_readback', 'weight_point_count',
    'weight_snapshot_readback', 'weight_preserved_state', 'weight_map_readback',
))
NATIVE_STAGES = GEOMETRY_STAGES | WEIGHT_STAGES
SCENARIO_CHECKS = frozenset((
    'render_tree_bounds', 'render_pass_description', 'render_pass_kind',
    'render_blend_channels', 'render_nested_insertion', 'render_lifo_removal', 'render_persistent_hierarchy',
    'scenario_build_identity', 'scenario_save', 'scenario_reopen_identity',
    'fields_reopen_state', 'render_reopen_state',
    'rig_tag_search', 'rig_joint_count', 'rig_map_dimensions', 'rig_weight_crosscheck',
    'rig_joint_insertion', 'rig_upload_boundary', 'rig_preserved_state',
    'skin_setup', 'skin_authored_state', 'skin_deformation', 'skin_reopen_state', 'skin_joint_pose',
    'rig_controls_setup', 'rig_controls_reopen', 'rig_controls_evaluation',
    'rig_controls_blend', 'rig_controls_branch', 'rig_controls_target_delete',
    'rig_build_identity', 'rig_save', 'rig_reopen_identity', 'rig_reopen_state',
))

class AcceptanceFailure(RuntimeError):
    def __init__(self, check, message):
        if check not in SCENARIO_CHECKS:
            raise ValueError('unknown acceptance check')
        super().__init__(message)
        self.acceptance_check = check


def native_stage(raw, nonce, sequence):
    """Accept only a bounded receipt for this exact owner session and request."""
    if type(raw) is not bytes or len(raw) > 160:
        return None
    prefix = f'OBD1 {nonce} {sequence} '.encode('ascii')
    if not raw.startswith(prefix):
        return None
    stage = raw[len(prefix):].decode('ascii', errors='replace')
    return stage if stage in NATIVE_STAGES else None
