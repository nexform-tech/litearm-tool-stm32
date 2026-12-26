# Third-Party Notices

`litearm-tool-stm32` is distributed under the Apache License 2.0 (see `LICENSE`).
The self-contained release bundles third-party components. Their licenses and
copyrights are summarized below; the full license texts are distributed in the
respective Python packages and wheels installed by `requirements.txt` and
`requirements-gripper.txt`.

| Component | License | Notes |
| --- | --- | --- |
| PyQt5 / Qt 5 | GPL v3 or Riverbank commercial license | This application redistributes PyQt5; if you do not hold a commercial Qt license you must comply with GPL v3, including providing corresponding source and license text. |
| PyOpenGL | BSD-3-Clause | OpenGL bindings. |
| NumPy | BSD-3-Clause | Numerical arrays. |
| pyqtgraph | MIT | Plotting widget. |
| pyserial | BSD-3-Clause | Serial port access. |
| PyYAML | MIT | YAML configuration. |
| pyusb | BSD-3-Clause | USB DFU access. |
| libusb / libusb-package | LGPL-2.1 | Dynamically linked USB backend; license text and source availability notice are included in the package. |
| litearm-python | Apache-2.0 | Project SDK (bundled from pinned release `v1.8.0`). |
| litegrip-python | Apache-2.0 | Gripper SDK (bundled from `>=1.4.0`). |

If you redistribute a release archive, keep this notice, `LICENSE`, and the
license files shipped inside the bundled Python packages. For a commercial
PyQt deployment, replace the GPL PyQt5 wheel with a commercially licensed Qt
build.
