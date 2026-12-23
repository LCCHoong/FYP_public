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

## Capture
- Run (fish): `.venv/bin/python capture/capture.py`. Ctrl+C stops it.
- Open the screen on the phone by hand, answer the prompts, hold still, press Enter.
- Check saved files: `.venv/bin/python capture/capture.py --check`
- Files go to `data/xml/` (raw, never commit). One row per capture goes to `data/meta/captures.csv`.
- It uses a USB phone first, then the last wireless address. `FYP_PHONE` forces one.
- If the link drops: nothing from that capture is saved. Fix the link, then press Enter to try again.
  - USB: replug the cable and unlock the phone.
  - Wireless: check Tailscale is on. After a phone restart, plug in USB and run `adb -d tcpip 5555`.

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
- Progress tracker, scrub review tool and the 30-screen pilot.

### 23 Dec 2026: capture script
- Built capture/capture.py. It only reads the screen. It never taps, types or opens apps.
- Trip cancelled, so capture runs on the PC with an Enter key trigger.
- Made 2 real captures (1 Shopee product, 1 Lazada search). Both passed `--check`.
- Reset the USB link during a capture. Nothing was saved and it reconnected.

Not done yet:
- Capture over wireless ADB or mobile data has not been tested with this script.
- Decide if captures.csv should be committed. It is untracked for now, so do not use `git add .`
- Celp to rewrite the code personally after capture is finished.

Next: progress tracker, scrub review tool, then the 30-screen pilot.
