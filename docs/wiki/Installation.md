# Installation and updates

## Install from PyPI

We recommend a **dedicated Python 3.12 environment** on Linux x86-64 and Apple silicon macOS. Choose Conda if you already use it, or use `venv` if Python 3.12 is installed.

### 1. Choose one environment

**Conda**

```sh
conda create -n cactusmemory python=3.12 pip
conda activate cactusmemory
```

**Python virtual environment**

```sh
python3.12 -m venv ~/.venvs/cactusmemory
source ~/.venvs/cactusmemory/bin/activate
```

### 2. Install and launch

In the environment you activated, install CactusMemory from [PyPI](https://pypi.org/project/cactusmemory/) and start the app.

```sh
pip install cactusmemory
cactusmemory
```

Choose **Try sample library** and search for `entropy`. Press **Enter** to preview a result. Keyword search works offline. The optional model for meaning search downloads only after you confirm.

In a new terminal, repeat just the activation command for your environment, then run `cactusmemory`.

### Update or uninstall

Choose **Settings → Quit CactusMemory** and activate the same environment. Run this command to update CactusMemory.

```sh
pip install --upgrade cactusmemory
```

To uninstall, run `pip uninstall cactusmemory`. Your local profile stays on disk. If you want to remove cached data, clear the index in each library and remove the optional model before quitting.

## Fedora and other Linux desktops

The PyPI installation above is enough to run CactusMemory. Linux desktops need OpenGL, XKB, font and XCB libraries.

### Optional Linux build from source

For a standalone desktop app, use Git, [uv](https://docs.astral.sh/uv/) and Python 3.12. On the [CactusMemory repository page](https://github.com/StochasticCactus/CactusMemory), select **Code → SSH** and copy the URL. In a new terminal, type `git clone` followed by a space, paste the URL and press Enter.

Run these commands from the `CactusMemory` directory in your new or existing checkout.

```sh
uv sync --locked
uv run --locked python scripts/build.py
```

The build creates a standalone app in `dist/cactusmemory/`. To launch it directly, run `./dist/cactusmemory/cactusmemory`.

### Optional Linux desktop launcher

After a successful build, you can add the app to your applications menu. From the repository root, run the following commands.

```sh
cd dist/cactusmemory
sh install.sh
```

The script installs a menu entry, an icon and a link at `~/.local/bin/cactusmemory`. It points to the standalone executable, so keep the whole folder in place. If you move the folder, run `sh install.sh` again from its new location. For a keyboard shortcut, use `~/.local/bin/cactusmemory --show`.

To update the standalone app, quit it, rebuild from the updated source and rerun the launcher script if you use it. A pip upgrade only updates the copy in your Python environment.

## macOS on Apple silicon

Use the PyPI instructions above. If you already have a macOS beta archive, verify its SHA-256 checksum against the release manifest, extract the ZIP and open **CactusMemory.app**. This beta has no Developer ID signature or notarization. If macOS blocks the app, use the Python environment instead.

For development and testing, see the [contributor guide](../../CONTRIBUTING.md).
