# Local licensed integration

Use a dedicated Windows machine running Cinema 4D 2027.0, with an existing valid license for that machine. Install Visual Studio 2022 C++ build tools, Windows SDK, CMake, Python 3 and PowerShell 7. Launch c4dpy interactively once and complete its normal licensing flow, then exit it. The [vendor manual](https://developers.maxon.net/docs/py/2027_0_0/manuals/manual_standalone_interpreter.html) documents the first-run menu.

From the repository root:

```powershell
pwsh -File scripts/build-and-test-cinema4d.ps1 -Cinema4D 'C:\Program Files\Maxon\Maxon Cinema 4D 2027' -ConfirmAuthorizedHost
```

Adjust the installed directory and supply an official matching `-SdkArchive` if needed. For native compilation without any host launch use `-BuildOnly` instead of `-ConfirmAuthorizedHost`. The script stages a private build in a fresh temporary directory and prints its location. The SDK and binary remain local. Experimental IDs are only suitable for an isolated lab; use assigned IDs for production. The launcher reads the existing license; it neither logs in nor assigns/releases licenses.

The output directory includes `build-summary.json` (SDK/binary digests and Windows SDK) and, for a live test, `existing-host-summary.json`. Share only these sanitized reports. The synchronous plugin checks and asynchronous mailbox marker are separate; a successful build is not a live result. Do not run on an artist's working session, or attach a licensed machine to a public-repository self-hosted runner.

## Acceptance record — 2026-12-14

- [Standalone build, actual SDK](https://github.com/en0ma/Max/actions/runs/49342558023): succeeded, SDK SHA-256 `a3704a7c7d87d1ea000615ac63efbb28a033ea69f0d51fa4f72f82ce39073daf`, binary SHA-256 `a5a96dbb6afaf5959e6d378cdf3745203fdd88e214614bb1273a5e308b56d2cf`, Windows SDK 10.0.26100.0. The run used BuildOnly and did not launch Cinema 4D.
- [Integration regression tests](https://github.com/en0ma/Max/actions/runs/49342557938): 26 passed; authorized live-host job skipped.
- [Most recent credentialed experiment](https://github.com/en0ma/Max/actions/runs/49336057763): build, MX1 authentication, entitlement lookup, release and logout succeeded. The corrected direct-login syntax timed out after 180.16 seconds without a host report; no licensing prompt was detected in captured output. No native runtime evidence.

Next acceptance step: run the documented local command on an already authorized machine and inspect `existing-host-summary.json`. The temporary credentialed PR trigger has been removed; manual workflows remain available. Do not treat a green build-only job or successful cleanup as a licensed runtime pass.

## Interactive prompt regression coverage

The experimental `interactive_login.py` console driver remains separate from the existing-license acceptance path. The standard startup CI runs its fictional prompt fixtures without credentials, Maxon installation or pywinpty. Repeated menu or credential prompts and denials are terminal; the driver does not resend prompt responses. The direct-account workflow uses the original explicitly authorized manual job on a private repository and dedicated runner; no commit-specific credentialed PR trigger is retained. No interactive host success is implied by passing these fixtures.

## Manual hosted interactive acceptance

The existing Live direct Maxon Account native evaluation workflow supports an owner-dispatched Windows hosted interactive experiment from the integration branch. The main-branch dispatch retains its original direct-account behavior. Use only an account with a license that is available and authorized for the fresh runner; a previously started device-bound trial is not transferable. Configure `MAXON_EMAIL` and `MAXON_PASSWORD` as Actions secrets, never workflow inputs. Run from a trusted checked-out revision only:

```bash
gh workflow run live-direct-native.yml --repo en0ma/Max --ref test/interactive-cinema4d-acceptance -f confirm_authorized_license=true
````

The manual job builds before login, uses the vendor's interactive prompts once and runs the baseline and native command in one process. The artifact contains only fixed diagnostic reports. No trial activation, explicit assignment, transfer or automatic credentialed PR job is introduced. Check baseline, native markers, process status, cleanup and mailbox evidence separately. For an existing licensed device, prefer the local build-and-test command above; it leaves its license untouched.

The interactive host deadline defaults to 1800 seconds (30 minutes). The manual workflow offers 300, 600, 900 or 1800 seconds; the launcher accepts `OMNI_HOST_TIMEOUT_SECONDS` between 180 and 1800 seconds. The interactive step has a 40-minute cap to accommodate bounded cleanup. A denied or repeated prompt still stops immediately. The report includes the selected deadline and elapsed time; extending the timeout does not change license eligibility or verify live execution. The older main-branch direct-login path is unchanged.

### Interactive run 49376642993

The 900-second setting was applied, but c4dpy exited normally after 11.64 seconds after the account menu, email and password had been submitted. No script marker or live report was observed. The cleanup login, release and logout succeeded; this does not establish successful host login. A first-run-only exit is a hypothesis, not confirmed. The next experiment permits one normal, non-credentialed script launch on the same authorized runner only following a clean first exit without a report, denial, selection prompt or script marker. It shares the original deadline, retains both diagnostic reports, and performs cleanup afterward. No repeated credential submission to c4dpy, trial start, assignment or cross-device transfer is attempted.

### Interactive run 49383097342

The first process exited with code 0 after 14.05 seconds without script evidence. The same-device launch timed out after 1785.12 seconds without any Python or native markers; its vendor log was 264 bytes. Cleanup succeeded. Neither a usable license nor a plugin defect has been established. The next experiment excludes the additional module path from the first and optional second launch, requires a successful stock-host cube roundtrip, and only then loads the native module in a separate existing-license process within the same 1800-second budget. It records stock-host evidence and native evidence separately. If the stock baseline fails again, prioritize an already licensed dedicated machine or vendor support rather than repeatedly increasing timeouts.

## Hosted runtime-only acceptance via Maxon App

The live-direct-native workflow's acceptance branch offers `mx1_runtime` (default) and the older `interactive_native` path. Select an available transferable Cinema 4D or Maxon One commercial seat, confirm that this runner is authorized and the seat is free, and dispatch with `host_timeout_seconds=1800`. The runtime-only route skips SDK compilation, installs official signed software, logs in with MX1, checks the exact selected commercial entitlement, assigns the seat and starts stock c4dpy using the documented Maxon App license model. It does not activate or transfer trials. It requires a fresh challenge echoed by the real host, a positive Cinema 4D version and process ID, cube parameter readback, and a nonempty native scene file. The workflow uploads `maxon-license-summary.json` and `cinema4d-runtime-proof.c4d` only if the latter is produced by verified runtime execution. Cleanup releases the assigned seat and logs out. No raw vendor logs or credentials are published. A missing entitlement, failed assignment, failed launch or missing proof is a failed acceptance, never a live pass. Native command execution is a separate milestone.

### Trial runtime path (run 49469797414)

The account lists a Maxon One trial but neither commercial product. Use `trial_runtime`, now the default on the acceptance branch. Existing trial: leave `start_trial` false and launch only on a runner authorized for that existing device-bound entitlement. A first activation is opt-in and only attempted when no trial is listed and the vendor status query succeeds; vendor acceptance is required. Never restart, assign or transfer a trial. The one-time local cleanup attempt described below is limited to a trial started by that same job. Hosted runners are disposable: an activated trial from an earlier job cannot be assumed usable on a later runner. For a durable trial evaluation use a dedicated private self-hosted GitHub Actions runner authorized by Maxon, or ask Maxon support to resolve an entitlement bound to a discarded runner. The acceptance report and fresh `.c4d` artifact must establish actual execution; account lookup is not enough.

### Trial run 49472090542

The trial is listed and refreshed, but the host reports a licensing error before Python starts. Maxon recommends the latest release specifically for trial licensing errors: https://support.maxon.net/hc/en-us/articles/15113764879772-Why-am-I-getting-a-license-error-in-Cinema-4D-when-using-my-Maxon-One-trial-license . The trial-only installer is now 2027.1.1, released December 9, 2026; native compilation remains pinned to the previous SDK. Console output is enabled for the runtime experiment. No device identity or license state is modified beyond the official authorized login workflow.

The trial launcher now prints a startup heartbeat after five seconds and approximately every thirty seconds, including vendor log byte counts and recognized diagnostic phrases. The final summary preserves recognized phrases from console and vendor logs and the startup timeline. Only a fixed vocabulary is published; no arbitrary log lines, raw screenshots, account identifiers or credentials are uploaded in this public repository. The exact vendor message may still require a private support log.

### Same-device trial cleanup

At the owner's request, the trial runtime launcher now attempts the vendor's documented `license release` command once, before logout, only when this exact job successfully started the trial and can identify one unambiguous trial product. It then refreshes and lists the entitlement again, records the command results separately, and logs out even if release fails. No existing trial is released. The list contains entitlements, not independently verified server-side assignment status; `release_verified` remains false and no cross-device use is inferred. Maxon's trial-specific policy explicitly prohibits releasing or moving an activated trial: https://support.maxon.net/hc/en-us/articles/4817526240156-How-do-I-switch-TO-and-FROM-my-Trial-Cinema-4D-Lite-or-Subscription-license . The general MX1 release command may be refused or report success without a change. A runtime pass is separate from release status. The cleanup does not override vendor decisions or authorize additional trials.

### Live runtime milestone and native follow-up

Run [49492126012](https://github.com/en0ma/Max/actions/runs/49492126012) verified stock Cinema 4D 2027.1.1, cube readback, and an 81,723-byte scene in 13.25 seconds. Release returned success but server-side release was not verified. The new `trial_native` choice compiles the module against the SDK bundled with 2027.1.1 before any account login or trial activation, runs the verified stock path, then launches the existing integration smoke with the module on the same authorized machine and in the same Maxon App session. Both host launches share the selected timeout. Native acceptance requires a fresh challenge, matching host version, successful plugin lookup and command dispatch, and all five native markers. Mailbox event evidence remains separate. Cleanup still occurs in the same job. Use only an entitlement authorized by Maxon on the selected device; do not create replacement accounts to circumvent trial limits. No claim of actual native execution until the live report passes.

Run 49494766002 compiled the native module against the 2027.1.1 SDK but skipped the licensed runtime step because its condition omitted `trial_native`. The corrected workflow explicitly includes both trial modes, fails early if authorization is not confirmed, runs launcher fixtures before native installation, and requires a native acceptance report before marking the native job successful. The fixture path assertion now compares resolved Windows paths, including short-name aliases. No license operation was performed by the skipped native step.

Run [49499588288](https://github.com/en0ma/Max/actions/runs/49499588288) verified stock runtime and emitted all five C++ probe markers in the native process, but the Python wrapper exited 1 with a traceback and the outer report did not retain plugin/command flags. The likely cause is document restoration/disposal in the inner `finally` before evidence is written; the exact exception was not captured. Maxon documents that `InsertBaseDocument` implicitly activates the document and that `SetActiveDocument` requires an inserted document (https://developers.maxon.net/docs/py/2027_0_0/modules/c4d.documents/index.html). The disposable-process-only probe now leaves document disposal to c4dpy shutdown, writes the report before teardown, and exposes allowlisted stage/error-type fields; the outer harness retains partial evidence even on exceptions. Acceptance still requires exit 0, fresh report, successful command and all five markers. The asynchronous mailbox callback remains unverified.

Run [49508876602](https://github.com/en0ma/Max/actions/runs/49508876602) found the native plugin and all five markers with no Python exception, but CallCommand's truth value was false. The C++ SDK declares CallCommand void (https://developers.maxon.net/docs/cpp/2027_0_0/page_manual_command.html), and the Python SDK does not document a success return. In the nonce-bound native acceptance path, the disposable test cube is named with the launcher's fresh 32-hex challenge. Only after all native assertions pass, the C++ command appends a fixed receipt suffix to that tagged object and checks it, then logs a sixth marker. Python reads the actual object name back and the launcher requires that receipt, the sixth marker, all five assertions, a matching nonce/version, and exit zero. The dispatcher truth value and type remain diagnostics; a truthy dispatcher without a receipt fails. No licensing behavior is changed. Legacy probes without a nonce retain their existing strict dispatch check.
