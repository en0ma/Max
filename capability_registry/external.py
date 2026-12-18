"""External document native acceptance contracts. No automatic admission."""
from capability_registry.registry import key_for

SPLINE_PRIMITIVES=(
    "Osplineprofile","Osplineflower","Osplinetext","Osplinenside","Ospline4side","Osplinecircle",
    "Osplinearc","Osplinecissoid","Osplinecycloid","Osplinehelix","Osplinerectangle","Osplinestar","Osplinecogwheel",
)

OBJECT_TYPES=(
    *SPLINE_PRIMITIVES,
    "Onull","Ojoint","Ocamera","Olight","Ocube","Osphere","Ocone","Ocylinder","Oplane","Otorus","Odisc","Otube","Opyramid",
    "Ocapsule","Oplatonic","Ooiltank","Osinglepoly","Oinstance","Osds","Oboole","Obooleangenerator",
    "Osymmetry","Osymmetrygenerator","Oremesh","Oarray","Oloft","Olathe","Osweep","Oextrude",
    "Obend","Obulge","Oshear","Otaper","Otwist","Osplinedeformer","Ospherify","Owrap","Omelt",
)

SPECS = [
{"method":"effective_take_camera","signature":"BaseTake::GetEffectiveCamera(TakeData*,BaseTake*&) -> BaseObject*","receiver":"document","effect":"read","args":["take_index"],"result":"effective_camera"},
{"method":"take_at","signature":"TakeData::GetMainTake() -> BaseTake*","receiver":"document","effect":"read","args":["take_index"],"result":"take_info"},
{"method":"take_render_data","signature":"BaseTake::GetRenderData(TakeData*) -> RenderData*","receiver":"document","effect":"read","args":["take_index"],"result":"resource"},
{"method":"effective_take_render_data","signature":"BaseTake::GetEffectiveRenderData(TakeData*,BaseTake*&) -> RenderData*","receiver":"document","effect":"read","args":["take_index"],"result":"resource"},
{"method":"take_camera","signature":"BaseTake::GetCamera(TakeData*) -> BaseObject*","receiver":"document","effect":"read","args":["take_index"],"result":"resource"},
{"method":"set_take_camera","signature":"BaseTake::SetCamera(TakeData*,BaseObject*) -> void","receiver":"document","effect":"write","args":["take_index","take_target"],"result":"void"},
{"method":"active_render_data","signature":"BaseDocument::GetActiveRenderData() -> RenderData*","receiver":"document","effect":"read","args":[],"result":"resource"},
{"method":"first_multipass","signature":"RenderData::GetFirstMultipass() -> MultipassObject*","receiver":"render","effect":"read","args":[],"result":"resource"},
{"method":"multipass_child","signature":"GeListNode::GetDown() -> GeListNode*","receiver":"render","effect":"read","args":[],"result":"resource"},
{"method":"next_multipass","signature":"MultipassObject::GetNext() -> MultipassObject*","receiver":"render","effect":"read","args":[],"result":"resource"},
{"method":"first_video_post","signature":"RenderData::GetFirstVideoPost() -> BaseVideoPost*","receiver":"render","effect":"read","args":[],"result":"resource"},
{"method":"next_video_post","signature":"BaseVideoPost::GetNext() const -> BaseVideoPost*","receiver":"render","effect":"read","args":[],"result":"resource"},
{"method":"scene_camera","signature":"BaseDraw::GetSceneCamera(BaseDocument*) const -> BaseObject*","receiver":"document","effect":"read","args":[],"result":"resource"},
{"method":"set_scene_camera","signature":"BaseDraw::SetSceneCamera(BaseObject*,Bool) -> void","receiver":"document","effect":"write","args":["element_or_null"],"result":"void"},
  {
    "method": "first_object",
    "signature": "BaseDocument::GetFirstObject() const -> BaseObject*",
    "receiver": "document",
    "effect": "read",
    "args": [],
    "result": "resource"
  },
  {
    "method": "first_material",
    "signature": "BaseDocument::GetFirstMaterial() const -> BaseMaterial*",
    "receiver": "document",
    "effect": "read",
    "args": [],
    "result": "resource"
  },
  {
    "method": "down",
    "signature": "BaseObject::GetDown() const -> const BaseObject*",
    "receiver": "object",
    "effect": "read",
    "args": [],
    "result": "resource"
  },
  {
    "method": "next_object",
    "signature": "BaseObject::GetNext() const -> const BaseObject*",
    "receiver": "object",
    "effect": "read",
    "args": [],
    "result": "resource"
  },
  {
    "method": "up",
    "signature": "BaseObject::GetUp() const -> const BaseObject*",
    "receiver": "object",
    "effect": "read",
    "args": [],
    "result": "resource"
  },
  {
    "method": "next_material",
    "signature": "BaseMaterial::GetNext() const -> const BaseMaterial*",
    "receiver": "material",
    "effect": "read",
    "args": [],
    "result": "resource"
  },
  {
    "method": "get_type",
    "signature": "C4DAtom::GetType() const -> Int32",
    "receiver": "element",
    "effect": "read",
    "args": [],
    "result": "int32"
  },
  {
    "method": "get_name",
    "signature": "BaseList2D::GetName() const -> String",
    "receiver": "element",
    "effect": "read",
    "args": [],
    "result": "text"
  },
  {
    "method": "set_name",
    "signature": "BaseList2D::SetName(const String&,Bool) -> void",
    "receiver": "element",
    "effect": "write",
    "args": [
      "text",
      "true"
    ],
    "result": "void"
  },
  {
    "method": "get_pos",
    "signature": "BaseObject::GetRelPos() const -> Vector",
    "receiver": "object",
    "effect": "read",
    "args": [],
    "result": "vector"
  },
  {
    "method": "set_pos",
    "signature": "BaseObject::SetRelPos(const Vector&) -> void",
    "receiver": "object",
    "effect": "write",
    "args": [
      "vector"
    ],
    "result": "void"
  },
  {
    "method": "get_rot",
    "signature": "BaseObject::GetRelRot() const -> Vector",
    "receiver": "object",
    "effect": "read",
    "args": [],
    "result": "vector"
  },
  {
    "method": "set_rot",
    "signature": "BaseObject::SetRelRot(const Vector&) -> void",
    "receiver": "object",
    "effect": "write",
    "args": [
      "vector"
    ],
    "result": "void"
  },
  {
    "method": "get_scale",
    "signature": "BaseObject::GetRelScale() const -> Vector",
    "receiver": "object",
    "effect": "read",
    "args": [],
    "result": "vector"
  },
  {
    "method": "set_scale",
    "signature": "BaseObject::SetRelScale(const Vector&) -> void",
    "receiver": "object",
    "effect": "write",
    "args": [
      "vector"
    ],
    "result": "void"
  },
  {
    "method": "save_copy",
    "signature": "external.document.save_copy.v1",
    "receiver": "document",
    "effect": "write",
    "args": [],
    "result": "bool"
  },
  {
    "method": "get_time",
    "signature": "BaseDocument::GetTime() const -> const BaseTime&",
    "receiver": "document",
    "effect": "read",
    "args": [],
    "result": "seconds"
  },
  {
    "method": "set_time",
    "signature": "BaseDocument::SetTime(const BaseTime&) -> void",
    "receiver": "document",
    "effect": "write",
    "args": [
      "seconds"
    ],
    "result": "void"
  },
{"method":"get_graph","signature":"NodeMaterial::GetGraph(const Id&) const -> Result<const NodesGraphModelRef&>","receiver":"material","effect":"read","args":["text"],"result":"resource"},
{"method":"graph_root","signature":"GraphModelInterface::GetViewRoot() -> GraphNode","receiver":"graph","effect":"read","args":[],"result":"resource"},
{"method":"graph_id","signature":"GraphNode::GetId() const -> const InternedId&","receiver":"graph_node","effect":"read","args":[],"result":"text"},
{"method":"graph_kind","signature":"GraphNode::GetKind() const -> NODE_KIND","receiver":"graph_node","effect":"read","args":[],"result":"int32"},
{"method":"graph_find","signature":"GraphNodeFunctions::FindChild(const Id&) const -> Result<GraphNode>","receiver":"graph_node","effect":"read","args":["text"],"result":"resource"},
{"method":"graph_ports","signature":"GraphNodeFunctions::GetPortList(PORT_DIR) const -> Result<GraphNode>","receiver":"graph_node","effect":"read","args":["port_dir"],"result":"resource"},
{"method":"graph_get_bool","signature":"GraphNodeFunctions::GetDefaultValue<Bool>() const -> Result<const Bool&>","receiver":"graph_node","effect":"read","args":[],"result":"bool"},
{"method":"graph_get_int32","signature":"GraphNodeFunctions::GetDefaultValue<Int32>() const -> Result<const Int32&>","receiver":"graph_node","effect":"read","args":[],"result":"int32"},
{"method":"graph_get_string","signature":"GraphNodeFunctions::GetDefaultValue<String>() const -> Result<const String&>","receiver":"graph_node","effect":"read","args":[],"result":"text"},
{"method":"graph_get_vector","signature":"GraphNodeFunctions::GetDefaultValue<Vector64>() const -> Result<const Vector64&>","receiver":"graph_node","effect":"read","args":[],"result":"vector"},
{"method":"graph_get_color","signature":"GraphNodeFunctions::GetDefaultValue<Color64>() const -> Result<const Color64&>","receiver":"graph_node","effect":"read","args":[],"result":"vector"},
{"method":"graph_get_matrix","signature":"GraphNodeFunctions::GetDefaultValue<Matrix>() const -> Result<const Matrix&>","receiver":"graph_node","effect":"read","args":[],"result":"matrix"},
{"method":"graph_get_real","signature":"GraphNodeFunctions::GetDefaultValue<Float64>() const -> Result<const Float64&>","receiver":"graph_node","effect":"read","args":[],"result":"real"},
{"method":"graph_set_bool","signature":"GraphNodeFunctions::SetDefaultValue<Bool>(Bool) const -> Result<Bool>","receiver":"graph_node","effect":"write","args":["bool"],"result":"bool"},
{"method":"graph_set_int32","signature":"GraphNodeFunctions::SetDefaultValue<Int32>(Int32) const -> Result<Bool>","receiver":"graph_node","effect":"write","args":["int32"],"result":"bool"},
{"method":"graph_set_string","signature":"GraphNodeFunctions::SetDefaultValue<String>(String) const -> Result<Bool>","receiver":"graph_node","effect":"write","args":["text"],"result":"bool"},
{"method":"graph_set_vector","signature":"GraphNodeFunctions::SetDefaultValue<Vector64>(Vector64) const -> Result<Bool>","receiver":"graph_node","effect":"write","args":["vector"],"result":"bool"},
{"method":"graph_set_color","signature":"GraphNodeFunctions::SetDefaultValue<Color64>(Color64) const -> Result<Bool>","receiver":"graph_node","effect":"write","args":["vector"],"result":"bool"},
{"method":"graph_set_matrix","signature":"GraphNodeFunctions::SetDefaultValue<Matrix>(Matrix) const -> Result<Bool>","receiver":"graph_node","effect":"write","args":["matrix"],"result":"bool"},
{"method":"graph_set_real","signature":"GraphNodeFunctions::SetDefaultValue<Float64>(Float64) const -> Result<Bool>","receiver":"graph_node","effect":"write","args":["real"],"result":"bool"},
{"method":"graph_child_at","signature":"GraphNodeFunctions::GetChildren(ValueReceiver<GraphNode>,NODE_KIND) const -> Result<Bool>","receiver":"graph_node","effect":"read","args":["index"],"result":"resource"},
{"method":"graph_connectable","signature":"GraphNodeFunctions::IsConnectable(const GraphNode&) const -> Result<Bool>","receiver":"graph_node","effect":"read","args":["graph_ref"],"result":"bool"},
{"method":"graph_disconnect","signature":"GraphNodeFunctions::RemoveConnections(PORT_DIR,Wires) const -> Result<void>","receiver":"graph_node","effect":"write","args":["graph_ref"],"result":"void"},
{"method":"graph_connect","signature":"GraphNodeFunctions::Connect(const GraphNode&,Wires,Bool) const -> Result<void>","receiver":"graph_node","effect":"write","args":["graph_ref","wire_mode","false"],"result":"void"},
{"method":"graph_wires","signature":"GraphNodeFunctions::GetWires(const GraphNode&) const -> Result<Wires>","receiver":"graph_node","effect":"read","args":["graph_ref"],"result":"int32"},
{"method":"get_fps","signature":"BaseDocument::GetFps() const -> Int32","receiver":"document","effect":"read","args":[],"result":"int32"},
{"method":"evaluate","signature":"BaseDocument::ExecutePasses(BaseThread*,Bool,Bool,Bool,BUILDFLAGS) -> Bool","receiver":"document","effect":"write","args":["null","true","true","true","evaluation_flags"],"result":"bool"},
{"method":"polygonize","signature":"BaseDocument::Polygonize(Bool) -> BaseDocument*","receiver":"document","effect":"write","args":["false"],"result":"bool"},
{"method":"abs_pos","signature":"BaseObject::GetAbsPos() const -> Vector","receiver":"object","effect":"read","args":[],"result":"vector"},
{"method":"graph_create_empty","signature":"NodeMaterial::CreateEmptyGraph(const Id&) -> Result<void>","receiver":"material","effect":"write","args":["sdk_id"],"result":"void"},
{"method":"graph_asset_at","signature":"NodesGraphModelInterface::GetSupportedAssets(const ValueReceiver<const AssetDescription&>&) -> Result<Bool>","receiver":"graph","effect":"read","args":["asset_index"],"result":"optional_text"},
{"method":"graph_add_child","signature":"GraphModelInterface::AddChild(const Id&,const Id&,const DataDictionary&) -> Result<GraphNode>","receiver":"graph","effect":"write","args":["sdk_id","sdk_id","null"],"result":"resource"},
{"method":"description_at","signature":"C4DAtom::GetDescription(Description*,DESCFLAGS_DESC) const -> Bool","receiver":"element","effect":"read","args":["description_index","none_flags"],"result":"description"},
{"method":"parameter_get","signature":"C4DAtom::GetParameter(const DescID&,GeData&,DESCFLAGS_GET) const -> Bool","receiver":"element","effect":"read","args":["desc_path","none_flags"],"result":"parameter_value"},
{"method":"parameter_set","signature":"C4DAtom::SetParameter(const DescID&,const GeData&,DESCFLAGS_SET) -> Bool","receiver":"element","effect":"write","args":["desc_path","parameter_value","none_flags"],"result":"bool"},
{"method":"graph_remove","signature":"GraphNodeFunctions::Remove() const -> Result<void>","receiver":"graph_node","effect":"write","args":[],"result":"void"},
{"method":"graph_group","signature":"NodesGraphModelInterface::MoveToGroup(const NodeSystem&,const Id&,const Block<const GraphNode>&) -> Result<GraphNode>","receiver":"graph","effect":"write","args":["null","sdk_id","graph_array"],"result":"resource"},
{"method":"plugin_at","signature":"FilterPluginList(AtomArray&,PLUGINTYPE,Bool) -> Bool","receiver":"document","effect":"read","args":["plugin_family","plugin_index","false"],"result":"plugin_type"},
{"method":"alloc_object","signature":"BaseObject::Alloc(Int32) static -> BaseObject*","receiver":"document","effect":"write","args":["object_type"],"result":"resource"},
{"method":"alloc_material","signature":"BaseMaterial::Alloc(Int32) static -> BaseMaterial*","receiver":"document","effect":"write","args":["material_type"],"result":"resource"},
{"method":"insert_object","signature":"BaseDocument::InsertObject(BaseObject*,BaseObject*,BaseObject*,Bool,Bool) -> void","receiver":"document","effect":"write","args":["detached_ref","element_or_null","element_or_null","false","true"],"result":"resource"},
{"method":"insert_material","signature":"BaseDocument::InsertMaterial(BaseMaterial*,BaseMaterial*,Bool) -> void","receiver":"document","effect":"write","args":["detached_ref","element_or_null","false"],"result":"resource"},
{"method":"remove_element","signature":"GeListNode::Remove() -> void","receiver":"element","effect":"write","args":[],"result":"resource"},
{"method":"free_object","signature":"BaseObject::Free(BaseObject*&) static -> void","receiver":"document","effect":"write","args":["detached_ref"],"result":"void"},
{"method":"free_material","signature":"BaseMaterial::Free(BaseMaterial*&) static -> void","receiver":"document","effect":"write","args":["detached_ref"],"result":"void"},
{"method":"first_tag","signature":"BaseObject::GetFirstTag() const -> const BaseTag*","receiver":"object","effect":"read","args":[],"result":"resource"},
{"method":"next_tag","signature":"BaseTag::GetNext() const -> const BaseTag*","receiver":"tag","effect":"read","args":[],"result":"resource"},
{"method":"cache_message","signature":"C4DAtom::Message(Int32,void*) -> Bool","receiver":"tag","effect":"write","args":["description_message","desc_path"],"result":"bool"},
{"method":"alloc_tag","signature":"BaseTag::Alloc(Int32) static -> BaseTag*","receiver":"document","effect":"write","args":["tag_type"],"result":"resource"},
{"method":"insert_tag","signature":"BaseObject::InsertTag(BaseTag*,BaseTag*) -> void","receiver":"object","effect":"write","args":["detached_ref","tag_or_null"],"result":"resource"},
{"method":"free_tag","signature":"BaseTag::Free(BaseTag*&) static -> void","receiver":"document","effect":"write","args":["detached_ref"],"result":"void"},
{"method":"alloc_shader","signature":"BaseShader::Alloc(Int32) static -> BaseShader*","receiver":"document","effect":"write","args":["positive_int32"],"result":"resource"},
{"method":"free_shader","signature":"BaseShader::Free(BaseShader*&) static -> void","receiver":"document","effect":"write","args":["detached_ref"],"result":"void"},
{"method":"insert_shader","signature":"BaseList2D::InsertShader(BaseShader*,BaseShader*) -> void","receiver":"element","effect":"write","args":["detached_ref","shader_or_null"],"result":"resource"},
{"method":"first_shader","signature":"BaseList2D::GetFirstShader() const -> BaseShader*","receiver":"element","effect":"read","args":[],"result":"resource"},
{"method":"next_shader","signature":"BaseShader::GetNext() -> BaseShader*","receiver":"shader","effect":"read","args":[],"result":"resource"},
{"method":"alloc_track","signature":"CTrack::Alloc(BaseList2D*,const DescID&) static -> CTrack*","receiver":"element","effect":"write","args":["track_path"],"result":"resource"},
{"method":"free_track","signature":"CTrack::Free(CTrack*&) static -> void","receiver":"document","effect":"write","args":["detached_ref"],"result":"void"},
{"method":"insert_track","signature":"BaseList2D::InsertTrackSorted(CTrack*) -> void","receiver":"element","effect":"write","args":["detached_ref"],"result":"resource"},
{"method":"first_track","signature":"BaseList2D::GetFirstCTrack() const -> const CTrack*","receiver":"element","effect":"read","args":[],"result":"resource"},
{"method":"next_track","signature":"CTrack::GetNext() const -> CTrack*","receiver":"track","effect":"read","args":[],"result":"resource"},
{"method":"track_curve","signature":"CTrack::GetCurve(CCURVE) const -> const CCurve*","receiver":"track","effect":"read","args":["key_offset","key_count"],"result":"curve_page"},
{"method":"track_move_key","signature":"CCurve::MoveKey(const BaseTime&,Int32,CCurve*,Bool,Bool) -> Int32","receiver":"track","effect":"write","args":["timeline_key","key_time"],"result":"key_change"},
{"method":"track_delete_key","signature":"CCurve::DelKey(Int32,Bool,Bool) -> Bool","receiver":"track","effect":"write","args":["timeline_key"],"result":"bool"},
{"method":"track_set_key","signature":"CKey::SetValue(CCurve*,Float) -> void","receiver":"track","effect":"write","args":["numeric_key","numeric_key"],"result":"key_change"},
{"method":"track_add_key","signature":"CCurve::AddKey(const BaseTime&,Int32*,Bool,Bool) -> CKey*","receiver":"track","effect":"write","args":["key_frame","key_value"],"result":"real"},
{"method":"track_description","signature":"CTrack::GetDescriptionID() const -> const DescID&","receiver":"track","effect":"read","args":[],"result":"text"},
{"method":"shader_down","signature":"BaseShader::GetDown() -> BaseShader*","receiver":"shader","effect":"read","args":[],"result":"resource"},
{"method":"insert_under","signature":"GeListNode::InsertUnder(GeListNode*) -> void","receiver":"detached_shader","effect":"write","args":["shader_ref"],"result":"resource"},
{"method":"modeling_command","signature":"SendModelingCommand(Int32,ModelingCommandData&) -> Bool","receiver":"object","effect":"write","args":["modeling_symbol","modeling_mode","modeling_selection","modeling_settings"],"result":"bool"},
{"method":"alloc_spline","signature":"SplineObject::Alloc(Int32,SPLINETYPE) static -> SplineObject*","receiver":"document","effect":"write","args":["spline_points","spline_type"],"result":"resource"},
{"method":"alloc_polygon","signature":"PolygonObject::Alloc(Int32,Int32) static -> PolygonObject*","receiver":"document","effect":"write","args":["mesh_points","mesh_faces","mesh_coordinates","mesh_indices"],"result":"resource"},
{"method":"resize_polygon","signature":"PolygonObject::ResizeObject(Int32,Int32) -> Bool","receiver":"object","effect":"write","args":["mesh_points","mesh_faces","mesh_coordinates","mesh_indices"],"result":"bool"},
{"method":"instance_reference","signature":"InstanceObject::GetReferenceObject(const BaseDocument*) const -> const BaseObject*","receiver":"object","effect":"read","args":[],"result":"resource"},
{"method":"instance_count","signature":"InstanceObject::GetInstanceCount() const -> UInt","receiver":"object","effect":"read","args":[],"result":"int32"},
{"method":"instance_multi","signature":"InstanceObject::IsMultiInstance() const -> Bool","receiver":"object","effect":"read","args":[],"result":"bool"},
{"method":"instance_matrix_slice","signature":"InstanceObject::GetInstanceMatrices() const -> const BaseArray<Matrix>*","receiver":"object","effect":"read","args":["mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"instance_deformed_slice","signature":"InstanceObject::GetInstanceDeformationMatrices() const -> const BaseArray<Matrix>*","receiver":"object","effect":"read","args":["mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"instance_original_slice","signature":"InstanceObject::GetInstanceUndeformedMatrices() const -> const BaseArray<Matrix>*","receiver":"object","effect":"read","args":["mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"instance_local_slice","signature":"InstanceObject::GetInstanceUndeformedLocalMatrices() const -> const BaseArray<Matrix>*","receiver":"object","effect":"read","args":["mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"cache_points","signature":"BaseObject::GetCache() -> BaseObject*","receiver":"object","effect":"read","args":["mesh_offset","cache_request"],"result":"cache_page"},
{"method":"deform_cache_points","signature":"BaseObject::GetDeformCache() -> BaseObject*","receiver":"object","effect":"read","args":["mesh_offset","cache_request"],"result":"cache_page"},
{"method":"pla_slice","signature":"PLAData::GetVariableTags(PointTag*&,TangentTag*&) -> void","receiver":"track","effect":"read","args":["key_offset","mesh_offset","snapshot_count"],"result":"pla_page"},
{"method":"camera_projection","signature":"CameraObject::GetProjection() const -> Int32","receiver":"object","effect":"read","args":[],"result":"int32"},
{"method":"camera_zoom","signature":"CameraObject::GetZoom() const -> Float","receiver":"object","effect":"read","args":[],"result":"real"},
{"method":"camera_aperture","signature":"CameraObject::GetAperture() const -> Float","receiver":"object","effect":"read","args":[],"result":"real"},
{"method":"camera_offset","signature":"CameraObject::GetOffset() const -> Vector","receiver":"object","effect":"read","args":[],"result":"vector"},
{"method":"graph_node_asset_at","signature":"NodesGraphModelInterface::GetAllAssetIds(const GraphNode&,const ValueReceiver<const IdAndVersion&>&) const -> Result<Bool>","receiver":"graph_node","effect":"read","args":["node_asset_index"],"result":"optional_text"},
{"method":"graph_parent","signature":"GraphNodeFunctions::GetParent() const -> Result<GraphNode>","receiver":"graph_node","effect":"read","args":[],"result":"resource"},
{"method":"set_instance_matrix","signature":"InstanceObject::SetInstanceMatrix(UInt,const Matrix&) -> Result<void>","receiver":"object","effect":"write","args":["instance_index","matrix","matrix"],"result":"bool"},
{"method":"instance_colors","signature":"InstanceObject::GetInstanceColors() const -> const BaseArray<Color64>*","receiver":"object","effect":"read","args":["mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"joint_rest_state","signature":"CAWeightTag::GetJointRestState(Int32) const -> JointRestState","receiver":"tag","effect":"read","args":["joint_index"],"result":"joint_rest"},
{"method":"set_joint_rest_state","signature":"CAWeightTag::SetJointRestState(Int32,const JointRestState&) -> void","receiver":"tag","effect":"write","args":["joint_index","joint_ref","joint_rest","joint_rest"],"result":"void"},
{"method":"weight_geometry_matrix","signature":"CAWeightTag::GetGeomMg() const -> Matrix","receiver":"tag","effect":"read","args":[],"result":"matrix"},
{"method":"set_weight_geometry_matrix","signature":"CAWeightTag::SetGeomMg(const Matrix&) -> void","receiver":"tag","effect":"write","args":["matrix","matrix"],"result":"void"},
{"method":"joint_weight_map","signature":"CAWeightTag::GetWeightMap(Int32,Float32*,Int32,Bool) const -> void","receiver":"tag","effect":"read","args":["joint_index","joint_map_count"],"result":"joint_map"},
{"method":"set_joint_weight_maps","signature":"CAWeightTag::SetWeightMap(Int32,Float32*,Int32) -> Bool","receiver":"tag","effect":"write","args":["joint_maps"],"result":"bool"},
{"method":"joint_count","signature":"CAWeightTag::GetJointCount() const -> Int32","receiver":"tag","effect":"read","args":[],"result":"int32"},
{"method":"weight_joint","signature":"CAWeightTag::GetJoint(Int32,BaseDocument*) -> BaseObject*","receiver":"tag","effect":"read","args":["joint_index"],"result":"resource"},
{"method":"joint_weight","signature":"CAWeightTag::GetWeight(Int32,Int32) const -> Float","receiver":"tag","effect":"read","args":["joint_index","point_index"],"result":"real"},
{"method":"set_joint_weight","signature":"CAWeightTag::SetWeight(Int32,Int32,Float) -> Bool","receiver":"tag","effect":"write","args":["joint_index","point_index","weight","weight"],"result":"bool"},
{"method":"add_joint","signature":"CAWeightTag::AddJoint(BaseObject*) -> Int32","receiver":"tag","effect":"write","args":["joint_ref"],"result":"int32"},
{"method":"remove_joint","signature":"CAWeightTag::RemoveJoint(BaseObject*) -> void","receiver":"tag","effect":"write","args":["joint_ref"],"result":"void"},
{"method":"set_instance_colors","signature":"InstanceObject::SetInstanceColors(const BaseArray<Color64>&) -> Result<void>","receiver":"object","effect":"write","args":["instance_colors","instance_colors"],"result":"bool"},
{"method":"set_instance_matrices","signature":"InstanceObject::SetInstanceMatrices(const BaseArray<Matrix>&) -> Result<void>","receiver":"object","effect":"write","args":["instance_matrices","instance_matrices"],"result":"bool"},
{"method":"get_min_time","signature":"BaseDocument::GetMinTime() const -> BaseTime","receiver":"document","effect":"read","args":[],"result":"seconds"},
{"method":"get_max_time","signature":"BaseDocument::GetMaxTime() const -> BaseTime","receiver":"document","effect":"read","args":[],"result":"seconds"},
{"method":"get_loop_min_time","signature":"BaseDocument::GetLoopMinTime() const -> BaseTime","receiver":"document","effect":"read","args":[],"result":"seconds"},
{"method":"get_loop_max_time","signature":"BaseDocument::GetLoopMaxTime() const -> BaseTime","receiver":"document","effect":"read","args":[],"result":"seconds"},
{"method":"insert_multipass","signature":"RenderData::InsertMultipass(MultipassObject*,MultipassObject*) -> void","receiver":"render","effect":"write","args":["pass_type"],"result":"resource"},
{"method":"insert_multipass_child","signature":"GeListNode::InsertUnderLast(GeListNode*) -> void","receiver":"render","effect":"write","args":["pass_layer_type"],"result":"resource"},
{"method":"free_multipass","signature":"BaseList2D::Free(BaseList2D*&) static -> void","receiver":"render","effect":"write","args":[],"result":"void"},
{"method":"camera_focus","signature":"CameraObject::GetFocus() const -> Float","receiver":"object","effect":"read","args":[],"result":"real"},
{"method":"set_camera_focus","signature":"CameraObject::SetFocus(Float) -> Bool","receiver":"object","effect":"write","args":["real","real"],"result":"bool"},
{"method":"set_camera_zoom","signature":"CameraObject::SetZoom(Float) -> Bool","receiver":"object","effect":"write","args":["real","real"],"result":"bool"},
{"method":"set_camera_aperture","signature":"CameraObject::SetAperture(Float) -> Bool","receiver":"object","effect":"write","args":["real","real"],"result":"bool"},
{"method":"graph_connection_at","signature":"GraphNodeFunctions::GetConnections(PORT_DIR,const ValueReceiver<const GraphConnection&>&,Wires,GET_CONNECTIONS_MODE) const -> Result<Bool>","receiver":"graph_node","effect":"read","args":["port_dir","index"],"result":"resource"},
{"method":"mo_count","signature":"MoData::GetCount() const -> Int","receiver":"object","effect":"read","args":["mo_index"],"result":"int32"},
{"method":"mo_matrix","signature":"MoData::GetMatrixArray(Int32,Matrix) const -> MDArray<Matrix>","receiver":"object","effect":"read","args":["mo_index","mo_matrix","mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"mo_vector","signature":"MoData::GetVectorArray(Int32,Vector) const -> MDArray<Vector>","receiver":"object","effect":"read","args":["mo_index","mo_vector","mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"mo_real","signature":"MoData::GetRealArray(Int32,Float) const -> MDArray<Float>","receiver":"object","effect":"read","args":["mo_index","mo_real","mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"mo_long","signature":"MoData::GetLongArray(Int32,Int32) const -> MDArray<Int32>","receiver":"object","effect":"read","args":["mo_index","mo_long","mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"plugin_name","signature":"FindPlugin(Int32,PLUGINTYPE) -> BasePlugin*","receiver":"document","effect":"read","args":["positive_int32","plugin_family"],"result":"optional_text"},
{"method":"material_channel","signature":"Material::GetChannelState(Int32) -> Bool","receiver":"material","effect":"read","args":["channel"],"result":"bool"},
{"method":"set_material_channel","signature":"Material::SetChannelState(Int32,Bool) -> void","receiver":"material","effect":"write","args":["channel","bool","bool"],"result":"void"},
{"method":"material_average","signature":"BaseMaterial::GetAverageColor(Int32) -> Vector","receiver":"material","effect":"read","args":["channel"],"result":"vector"},
{"method":"texture_material","signature":"TextureTag::GetMaterial(Bool) const -> BaseMaterial*","receiver":"tag","effect":"read","args":[],"result":"resource"},
{"method":"set_texture_material","signature":"TextureTag::SetMaterial(BaseMaterial*) -> void","receiver":"tag","effect":"write","args":["element_or_null","element_or_null"],"result":"void"},
{"method":"mesh_point_count","signature":"PointObject::GetPointCount() const -> Int32","receiver":"object","effect":"read","args":[],"result":"int32"},
{"method":"mesh_face_count","signature":"PolygonObject::GetPolygonCount() const -> Int32","receiver":"object","effect":"read","args":[],"result":"int32"},
{"method":"mesh_create_ngon","signature":"Modeling::CreateNgon(C4DAtom*,Int32*,Int32,Int32) -> Int32","receiver":"object","effect":"write","args":["point_loop"],"result":"bool"},
{"method":"mesh_project_uv","signature":"GenerateUVW(const BaseObject*,const Matrix&,const TextureTag*,const Matrix&,BaseView*) -> UVWTag*","receiver":"object","effect":"write","args":["texture_projection","vector","vector","projection_scale"],"result":"bool"},
{"method":"mesh_weld_points","signature":"Modeling::WeldPoints(C4DAtom*,Int32,Int32) -> Bool","receiver":"object","effect":"write","args":["mesh_offset","mesh_offset"],"result":"bool"},
{"method":"mesh_weight_slice","signature":"VertexMapTag::GetDataAddressR() const -> const Float32*","receiver":"object","effect":"read","args":["mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"spline_segment_slice","signature":"SplineObject::GetSegmentR() const -> const Segment*","receiver":"object","effect":"read","args":["mesh_offset","mesh_slice_count"],"result":"index_buffer"},
{"method":"spline_tangent_slice","signature":"SplineObject::GetTangentR() const -> const Tangent*","receiver":"object","effect":"read","args":["mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"mesh_normal_slice","signature":"NormalTag::Get(ConstNormalHandle,Int32,NormalStruct&) static -> void","receiver":"object","effect":"read","args":["mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"mesh_uv_slice","signature":"UVWTag::Get(ConstUVWHandle,Int32,UVWStruct&) static -> void","receiver":"object","effect":"read","args":["mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"mesh_point_slice","signature":"PointObject::GetPointR() const -> const Vector*","receiver":"object","effect":"read","args":["mesh_offset","mesh_slice_count"],"result":"real_buffer"},
{"method":"mesh_face_slice","signature":"PolygonObject::GetPolygonR() const -> const CPolygon*","receiver":"object","effect":"read","args":["mesh_offset","mesh_slice_count"],"result":"index_buffer"},
{"method":"mesh_group_slice","signature":"PolygonObject::GetPolygonTranslationMap(Int32&,Int32*&) -> Bool","receiver":"object","effect":"read","args":["mesh_offset","mesh_slice_count"],"result":"index_buffer"},
{"method":"mesh_selection_slice","signature":"BaseSelect::IsSelected(Int32) const -> Bool","receiver":"object","effect":"read","args":["component_mode","mesh_offset","selection_page_size"],"result":"selection_page"},
{"method":"spline_segment_write","signature":"SplineObject::GetSegmentW() -> Segment*","receiver":"object","effect":"write","args":["mesh_offset","segment_pairs"],"result":"bool"},
{"method":"spline_tangent_write","signature":"SplineObject::GetTangentW() -> Tangent*","receiver":"object","effect":"write","args":["mesh_offset","tangents"],"result":"bool"},
{"method":"mesh_normal_write","signature":"NormalTag::Set(NormalHandle,Int32,const NormalStruct&) static -> void","receiver":"object","effect":"write","args":["mesh_offset","normal_corners"],"result":"bool"},
{"method":"mesh_uv_write","signature":"UVWTag::Set(UVWHandle,Int32,const UVWStruct&) static -> void","receiver":"object","effect":"write","args":["mesh_offset","uv_corners"],"result":"bool"},
{"method":"mesh_weight_write","signature":"VertexMapTag::GetDataAddressW() -> Float32*","receiver":"object","effect":"write","args":["mesh_offset","weights"],"result":"bool"},
{"method":"mesh_point_write","signature":"PointObject::GetPointW() -> Vector*","receiver":"object","effect":"write","args":["mesh_offset","mesh_write_coordinates"],"result":"bool"},
{"method":"modeling_description","signature":"Description::LoadDescription(Int32) -> Bool","receiver":"document","effect":"read","args":["modeling_symbol"],"result":"modeling_description"}
]

def rows():
    return [{"id":key_for(s["signature"]),"name":s["signature"],"signature":s["signature"],"method":s["method"],
             "receiver":s["receiver"],"effect":s["effect"],"arguments":s["args"],"result_type":s["result"],
             "runtime_enabled":False,"execution_strategy":"registered_command" if s["method"]=="save_copy" else "generated_cpp",
             "acceptance_only":True,"contextual":True,"scope":"external_document_copy"} for s in SPECS]

def generated_header():
    out="#pragma once\n// Generated from capability_registry/external.py.\n#include <string_view>\nnamespace omni::external {\nenum class Method { "
    out=out.replace("namespace omni::external", "#define OMNI_MODELING_OBJECT_TYPES(X) "+" ".join(f"X({name})" for name in OBJECT_TYPES)+"\nnamespace omni::external")
    out=out.replace("namespace omni::external", "#define OMNI_SPLINE_PRIMITIVES(X) "+" ".join(f"X({name})" for name in SPLINE_PRIMITIVES)+"\nnamespace omni::external")
    out+=", ".join(s["method"] for s in SPECS)+" };\nstruct Policy { std::string_view id; Method method; };\ninline constexpr Policy policies[]={\n"
    for s in SPECS:
        out+='    {"'+key_for(s["signature"])+'",Method::'+s["method"]+'},\n'
    return out+"};\ninline const Policy* find(std::string_view id) {for(const auto& p:policies)if(p.id==id)return &p;return nullptr;}\n}\n"
