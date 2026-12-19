# Local licensed integration

Use a dedicated Windows machine with an existing valid Cinema 4D license and a matching official C++ SDK. Install Visual Studio 2022 C++ tools, Windows SDK, CMake, Python 3 and PowerShell 7. Complete the vendor's ordinary licensing process separately if needed. OmniBridge does not manage account credentials or licenses.

From the repository root:

```powershell
pwsh -File scripts/build-and-test-cinema4d.ps1 -Cinema4D 'C:\Program Files\Maxon\Maxon Cinema 4D 2027' -SdkArchive 'C:\sdk.zip' -ConfirmAuthorizedHost
```

Use `-BuildOnly` for compile/link without a host launch. The script builds the C++ plugin, generates the matching SDK catalog, and runs the existing managed MCP conformance via the native worker on Commandline.exe. It does not launch the Cinema 4D Python interpreter. The native process writes the scene, PNGs, and acceptance receipt within the private session directory under the build output. A successful compile alone does not establish runtime success.

For a prebuilt module, use the native MCP entrypoint documented in the [README](../README.md#build-and-run), adding `--acceptance` for conformance. The manual existing-host workflow requires an explicitly authorized dedicated private runner and configured variables C4D_COMMANDLINE_PATH, C4D_MODULE_PATH, C4D_SCENE_CATALOG_PATH and C4D_SDK_ARCHIVE_PATH. Do not attach a licensed workstation to an untrusted runner or use an artist's active session.

Earlier credentialed and Python-host experiments are historical only; see the Git history and [historical handoff](live-runtime-handoff.md). They do not verify the native-only worker. No automatic activation, credential submission or license release is performed.

## Manual hosted native licensing

The restored `live-direct-native.yml` is manual-only on owner-controlled main or the current feature branch, with the existing `MAXON_EMAIL` and `MAXON_PASSWORD` Actions secrets. It builds the native module and matching SDK catalog before credentials are used. Choose `trial_native` for an existing authorized trial device (first activation is separately opt-in and vendor-controlled), or `mx1_native` for an available transferable commercial seat. It logs in through official MX1, refreshes the entitlement and runs the same native Commandline worker with the Maxon App license model. Commercial assignment is released after the attempt; trials are never reset, transferred or released by this controller. Vendor logout is attempted even on failure. The original vendor config is restored; only fixed proof/status fields are uploaded. No C4D Python SDK is used. The previous successful c4dpy run does not prove native Commandline licensing; actual licensed acceptance must pass this workflow. Dispatch on the PR branch if GitHub exposes the existing default-branch workflow, or after merge. Never enable first activation for an existing trial.
