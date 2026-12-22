# Progress

## Environment (22 Dec 2026)
- Python: 3.12.16 (from uv)
- Venv: .venv in the repo folder
- PyTorch: 2.16.0+rocm10.2, torchvision 0.29.2+rocm10.0
- ROCm: 10.2, comes with the PyTorch install. No system ROCm needed.
- GPU: RX 7800 XT (gfx1101). No HSA_OVERRIDE_GFX_VERSION needed.
- Hide the built-in Radeon 610M: `set -Ux HIP_VISIBLE_DEVICES 0`
- Activate (fish): `source .venv/bin/activate.fish`
- Install: `.venv/bin/pip install -r requirements.txt`
- Test: `.venv/bin/python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"`
- Expected: `True AMD Radeon RX 7800 XT`

## Phone link
- Nothing Phone (1) over Tailscale and wireless ADB (port 5555). Tested on mobile data on 22 Dec.
- Wireless mode turns off if the phone restarts. Plug in USB and run `adb -d tcpip 5555` again.

## Log

### 19–22 Dec 2026: environment setup
- Kept CLAUDE.md local through .gitignore. The privacy hook had blocked it (commit bc6c5e9).
- Deleted the old Python 3.14 .venv and made a new one on Python 3.12.
- Installed PyTorch for ROCm. The GPU check passed on the RX 7800 XT.
- Installed uiautomator2, Pillow, lxml, pandas and rapidocr-onnxruntime.
- Added requirements.txt with pinned versions (commit f68c32e).
- Installed Tailscale on the PC and the phone. Switched ADB to wireless.
- Read one home screen over mobile data: XML in 0.9 s, screenshot in 2.0 s. Nothing saved.

Not done yet:
- scrub/compare.py has not been run with the newer rapidocr (1.4.4, was 1.2.3).
- Capture script, progress tracker, scrub review tool and the 30-screen pilot.
