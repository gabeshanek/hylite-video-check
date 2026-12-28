# Contributing

Read the README and privacy notes. Open an issue with a reproducible description, expected and actual behavior, OS/Python/FFmpeg versions, then propose a focused pull request.

Use synthetic reproductions: no customer video, account credentials, private transcripts, personal paths or copyrighted assets. Include tests for changed behavior. Maintain strict read-only source handling and offline defaults. Do not add automatic downloads, telemetry, network/model providers, or write-to-source features without explicit design discussion. Represent heuristic warnings as candidates, not ground truth. Keep CLI exit codes stable. Confirm CLI and GUI smoke tests pass.

For new dependencies, document the official source, upstream license, version, distribution plan, privacy implications and reason. The core uses the Python standard library and external FFmpeg/FFprobe executables. The project source is MIT-licensed. By submitting a contribution, confirm that you have the right to license your contribution under MIT; do not include code or assets you are not authorized to share.
