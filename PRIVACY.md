# Privacy

Hylite Video Check is local-first. It reads a user-selected file, invokes local FFprobe/FFmpeg to inspect and decode streams, and writes fresh HTML and JSON reports in the chosen or default folder. It does not modify the source video. The reports include the base filename, not its full source path, stream metrics and time-based technical findings. It has no account requirement, telemetry or upload integration.

Optional dialogue checking reads a user-provided timestamped JSON or an explicitly selected local Whisper model. Offline environment flags and local_files_only are set for the optional ASR path. Transcript text is processed locally and excluded from reports. It does not identify speakers or guarantee accurate transcription.

The operating system, browser, installed dependencies and synced folders may have their own settings and network behavior. The app does not control those. Leave sensitive files and outputs in non-synced folders if appropriate (use CLI --out to choose the report location). Do not share reports containing sensitive filenames or findings. To remove reports, delete their report directories through your file manager.

Opening a report uses the system browser to open a local file. A code update or dependency installation is never performed automatically. Keep FFmpeg current; untrusted inputs may exploit media parser bugs. Do not use the tool as a sandbox for hostile files.
