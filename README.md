# Hylite Video Check

**Version 0.2.0 - MIT licensed.** A free, local-first preflight for finished videos. Catch technical problems before publishing. Watch and listen to the complete export before making a release decision.

## Start in two steps (Windows)
1. Download and extract this ZIP. Have Python 3.10+ (with Tkinter) and FFmpeg/FFprobe installed separately. Use the official [Python](https://www.python.org/downloads/) and [FFmpeg](https://ffmpeg.org/download.html) sources. Add Python and FFmpeg to PATH using their installers/instructions. No binaries or models are bundled. Tools installed through supported Windows WinGet layouts or a conventional C:\ffmpeg\bin folder can also be found automatically.
2. Double-click **Open Video Check.cmd**, choose your delivery profile and video, and scan. If a dependency is missing, the app explains what it needs; it does not download or install anything. Click Recheck tools after installing missing FFmpeg tools.

The finished report opens automatically in your browser. Reports are saved under Documents > Hylite Creative Studio > Video Check Reports, each in its own uniquely named directory, and the path is shown in the app. Open reports folder opens the directory. No second folder picker.

## Command line (Windows, macOS, Linux)
    python hylite_video_check.py "movie.mp4" --profile vertical --out "reports"

Python, FFmpeg and FFprobe are required. Tkinter is needed only for GUI mode, e.g. python hylite_video_check.py --gui. Windows is tested; other OSs still need verification.

Exit 0 = technically readable (may have review warnings); 2 = failed technical checks; 3 = scan could not complete. Report statuses PASS (technical only), REVIEW, FAIL. Green is not a guarantee of platform acceptance or artistic quality.

Checks: missing video/audio, corrupt decoding, silent or very quiet audio, possible clipping/headroom loss, quiet spans, audio/video length mismatches, container/codec, resolution, frame rate, pixel format and expected landscape/vertical ratio. Sample peak is not true peak or LUFS. Intentional quiet can be flagged. Multiple audio tracks are checked independently.

## Duplicate dialogue (optional)
    python hylite_video_check.py "movie.mp4" --transcript "transcript.json"
Timestamped JSON:
    [{"start":0.5,"end":2.2,"text":"Some spoken words here"}, {"start":4,"end":5.5,"text":"Other spoken words here"}]
Use segment word timestamps if available: words with individual start/end/word. The optional scanner flags exact non-overlapping six-word repeats. It reports approximate timestamps, not transcript text. Short repeats, inflection errors, duplicate voice timbres, paraphrases and speaker mismatch can be missed. Intentional repetitions and ASR errors can be flagged.

If faster-whisper is already installed and a local CTranslate2 Whisper model directory already exists:
    python hylite_video_check.py "movie.mp4" --local-model "path/to/local/model"
No automatic model download. The directory must have model.bin. CPU/int8; offline mode explicitly enabled. This optional feature is not needed for technical checks. The GUI does technical checks only.

## Privacy and limits
No account, no app telemetry, no media upload, no post or source editing. Reports contain the input base filename, stream properties, findings, and measurements. Keep reports private if filenames are sensitive. A synced Documents folder can sync the reports through your own system, independently of this app. See PRIVACY.md.

Always manually verify correct speaker, authentic voice and inflection, lip motion, sync, timing, visual continuity and audio quality. Duplicate dialogue detection does not identify duplicate actors or assess lip synchronization.

## Testing
    python tests/test_cli.py
    python tests/test_gui.py

Tests use synthetic color patterns and nonmusical noise. They require no downloads, but CLI tests require an FFmpeg build supporting libx264 and AAC encoding. GUI test runs hidden with simulated selections. Source hashes must stay unchanged. A synthetic example report is included.

## Project status
The original project source is licensed under MIT; see LICENSE, CONTRIBUTING.md, PRIVACY.md and THIRD_PARTY_NOTICE.md. No binaries, models, private media or account credentials included. Built and tested on Windows (Python 3.11, FFmpeg 9.0.2); fresh installations and macOS/Linux remain to be tested.
