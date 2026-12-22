set(target_base_name omnibridge_probe)
set(target_platforms windows macos)
# Public Cinema SDK archives differ in their optional Nodes API frameworks.
# Do not make the base native worker unbuildable or advertise unavailable APIs.
set(omni_graph_available 0)
if(IS_DIRECTORY "${CMAKE_SOURCE_DIR}/frameworks/graph.framework" AND
   IS_DIRECTORY "${CMAKE_SOURCE_DIR}/frameworks/nodes.framework" AND
   IS_DIRECTORY "${CMAKE_SOURCE_DIR}/frameworks/asset.framework")
    set(omni_graph_available 1)
    set(target_settings [=[
{
  "apis": ["cinema.framework", "core.framework", "graph.framework", "nodes.framework", "asset.framework"],
  "c4d": true,
  "moduleid": "@MODULE_ID@",
  "type": "DLL"
}
]=])
else()
    set(target_settings [=[
{
  "apis": ["cinema.framework", "core.framework"],
  "c4d": true,
  "moduleid": "@MODULE_ID@",
  "type": "DLL"
}
]=])
endif()
set(omni_command_registry_available 0)
if(IS_DIRECTORY "${CMAKE_SOURCE_DIR}/frameworks/command.framework")
    set(omni_command_registry_available 1)
    string(REPLACE "\"core.framework\"" "\"core.framework\", \"command.framework\"" target_settings "${target_settings}")
endif()
message(STATUS "OmniBridge optional command registry: ${omni_command_registry_available}")
message(STATUS "OmniBridge optional native graph frameworks: ${omni_graph_available}")
configure_file("${CMAKE_CURRENT_LIST_DIR}/omni_graph_build_config.h.in"
               "${CMAKE_CURRENT_LIST_DIR}/../source/omni_graph_build_config.h" @ONLY)
set(source_directories source)
set(enable_rtti OFF)
set(enable_exception_handling OFF)
MaxonTargets_ProcessCinemaTargetVars()
