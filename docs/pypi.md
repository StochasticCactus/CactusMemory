# CactusMemory

Find a page in a PDF, a line of code or a notebook cell by searching folders on your computer. CactusMemory is a desktop beta for Linux x86-64 and Apple silicon macOS.

## Install and run

We recommend a dedicated Python 3.12 environment. Activate your Conda environment or Python virtual environment before installing.

```sh
pip install cactusmemory
cactusmemory
```

On Linux, the first desktop launch adds **CactusMemory** to your applications menu. Keep the environment in place. You can then launch the app from the menu without opening a terminal.

Choose **Try sample library**, search for `entropy` and press Enter to open a result. To search your files, switch to **Settings → My library** and select a folder. Try `type:pdf "free energy"` or `lang:fortran histogram`.

![Search results for entropy in the sample library](https://raw.githubusercontent.com/StochasticCactus/CactusMemory/main/docs/screens/search-732.png)

Keyword search works offline. **Search by meaning** runs locally after an optional model download. The local index stores extracted text and paths without encryption. Set exclusions before adding sensitive folders.

[Installation and updates](https://github.com/StochasticCactus/CactusMemory/blob/main/docs/wiki/Installation.md) · [Search guide](https://github.com/StochasticCactus/CactusMemory/blob/main/docs/search.md) · [Report an issue](https://github.com/StochasticCactus/CactusMemory/issues)
