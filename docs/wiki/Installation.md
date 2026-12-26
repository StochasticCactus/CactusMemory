# Installation and updates

## From source

Install uv, obtain the project checkout and run `uv sync --locked` followed by `uv run --locked cactusmemory`. The project uses Python 3.12. A desktop Linux installation needs OpenGL, XKB, font and XCB libraries. Linux builds target x86-64. macOS builds target Apple silicon.

## From a beta archive

Compare the checksum with the release manifest before extracting. On Linux use `sha256sum CactusMemory-0.2.2-linux-x86_64.tar.gz`. On macOS use `shasum -a 256 CactusMemory-0.2.2-macOS-arm64.zip`. For a standalone checksum file, run `sha256sum -c CactusMemory-0.2.2-linux-x86_64.tar.gz.sha256` alongside the archive.

On Fedora, extract the directory and launch the executable inside it. Keep its runtime files together. Running `sh install.sh` in that folder places a launcher and icon in the user data directory and a link in `~/.local/bin`. If a desktop shortcut is easier, assign it to `cactusmemory --show` after installing.

On macOS, open the extracted app. This beta has no Developer ID signature or notarization. Use a source checkout if the system blocks the app.

## Changing versions or uninstalling

Use **Settings → Quit CactusMemory** first. Escape can leave the process running. Keep a new version in a fresh folder and rerun the Linux installer if needed.

To remove indexed content, use **Clear index** for each library you used. Remove the optional model separately. Wait for cleanup before quitting. Remove the application folder and any launcher, link and icon created by the installer. Removing the executable alone leaves your profile in Qt's application-local data directory.
