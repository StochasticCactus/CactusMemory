# Installation and updates

## Install from PyPI

Use Python 3.12 on Linux x86-64 or Apple silicon macOS. If you already have a suitable environment, skip the Conda step.

```sh
conda create -n cactusmemory python=3.12 pip
conda activate cactusmemory
```

Install CactusMemory from [PyPI](https://pypi.org/project/cactusmemory/) and launch it.

```sh
pip install cactusmemory
cactusmemory
```

Choose **Try sample library** and search for `entropy`. The optional meaning model downloads only after confirmation. For future sessions, activate the same environment and run `cactusmemory`. The pip package installs a command. The Linux archive below also provides an optional desktop launcher.

Linux desktops need OpenGL, XKB, font and XCB libraries.

## Update or uninstall with pip

Choose **Settings → Quit CactusMemory** and activate the environment where you installed the app. To update to the latest release on PyPI, run the following command.

```sh
pip install --upgrade cactusmemory
```

To uninstall, run `pip uninstall cactusmemory`. Your local profile stays on disk.

## From a beta archive

Compare the checksum with the release manifest before extracting. On Linux use `sha256sum CactusMemory-0.2.2-linux-x86_64.tar.gz`. On macOS use `shasum -a 256 CactusMemory-0.2.2-macOS-arm64.zip`. For a standalone checksum file, run `sha256sum -c CactusMemory-0.2.2-linux-x86_64.tar.gz.sha256` alongside the archive.

On Fedora, extract the directory and launch the executable inside it. Keep its runtime files together. Running `sh install.sh` in that folder places a launcher and icon in the user data directory and a link in `~/.local/bin`. If a desktop shortcut is easier, assign it to `cactusmemory --show` after installing.

On macOS, open the extracted app. This beta has no Developer ID signature or notarization. Use pip if the system blocks the app.

## Updating or removing an archive installation

Use **Settings → Quit CactusMemory** first. Escape can leave the process running. Keep a new version in a fresh folder and rerun the Linux installer if needed.

To remove indexed content, use **Clear index** for each library you used. Remove the optional model separately. Wait for cleanup before quitting. Remove the application folder and any launcher, link and icon created by the installer. Removing the executable alone leaves your profile in Qt's application-local data directory.
