# Third-party software and model notice

Hylite Video Check's original source is released under the MIT License. It is a standalone implementation, built with the Python standard library, and no third-party source snippets, binaries, model weights, fonts, commercial media or external visual assets are included in this repository. The example report is generated from a synthetic color test pattern and nonmusical noise.

Separately installed dependencies and models have their own licensing terms:

- Python standard library: https://docs.python.org/3/license.html
- Tcl/Tk (optional GUI runtime): https://www.tcl.tk/software/tcltk/license.html
- FFmpeg / FFprobe executables: https://ffmpeg.org/legal.html . Actual licensing depends on the chosen build and enabled components, including optional GPL components.
- Optional faster-whisper: https://github.com/SYSTRAN/faster-whisper
- Optional CTranslate2: https://github.com/OpenNMT/CTranslate2
- Optional local Whisper weights: consult the actual model card and applicable weight terms. This project does not download or distribute weights.

None of these dependencies are shipped or installed automatically. Check their upstream license and distribution terms for your usage. The MIT license applies to our own source, not to third-party code, executables, models, or media you analyze. This is information about the package, not legal clearance for your specific use.
