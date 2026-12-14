# Max — OmniBridge native host laboratory

R004: initial GitHub Actions host installation and optional compile and licensed smoke tests. Cinema 4D 2027.0.0 x64. No vendor binaries, license data or credentials are committed. R003 source archive is not imported.

Use Actions > Cinema 4D native lab. For optional compilation set repository variables C4D_PLUGIN_ID (assigned by Maxon), C4D_MODULE_ID (owned reverse-domain identifier), and C4D_SDK_URL if no SDK is bundled. For optional real headless smoke, use a dedicated licensed runner with labels cinema4d-licensed, Windows, X64 and set C4DPY_PATH. **Make the repository private before connecting a self-hosted runner.** Never run untrusted code on a licensed machine. Native compile and live execution are separate; the viewport requires GUI.
