set(target_base_name omnibridge_probe)
set(target_platforms windows macos)
set(target_settings [=[
{
  "apis": ["cinema.framework", "core.framework"],
  "c4d": true,
  "moduleid": "@MODULE_ID@",
  "type": "DLL"
}
]=])
set(source_directories source)
set(enable_rtti OFF)
set(enable_exception_handling OFF)
MaxonTargets_ProcessCinemaTargetVars()
