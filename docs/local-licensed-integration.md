# Local licensed integration

Use a dedicated Windows machine running Cinema 4D 2027.0, with an existing valid license for that machine. Install Visual Studio 2022 C++ build tools, Windows SDK, CMake, Python 3 and PowerShell 7. Launch c4dpy interactively once and complete its normal licensing flow, then exit it. The [vendor manual](https://developers.maxon.net/docs/py/2027_0_0/manuals/manual_standalone_interpreter.html) documents the first-run menu.

From the repository root:

```powershell
pwsh -File scripts/build-and-test-cinema4d.ps1 -Cinema4D 'C:\Program Files\Maxon\Maxon Cinema 4D 2027' -ConfirmAuthorizedHost
```

Adjust the installed directory and supply an official matching `-SdkArchive` if needed. For native compilation without any host launch use `-BuildOnly` instead of `-ConfirmAuthorizedHost`. The script stages a private build in a fresh temporary directory and prints its location. The SDK and binary remain local. Experimental IDs are only suitable for an isolated lab; use assigned IDs for production. The launcher reads the existing license; it neither logs in nor assigns/releases licenses.

The output directory includes `build-summary.json` (SDK/binary digests and Windows SDK) and, for a live test, `existing-host-summary.json`. Share only these sanitized reports. The synchronous plugin checks and asynchronous mailbox marker are separate; a successful build is not a live result. Do not run on an artist's working session, or attach a licensed machine to a public-repository self-hosted runner.
