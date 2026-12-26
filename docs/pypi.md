# CactusMemory

Find a page in a PDF, a line of code or a notebook cell by searching folders on your computer. CactusMemory is a desktop beta for Linux x86-64 and Apple silicon macOS.

**CactusMemory comes with ABSOLUTELY NO WARRANTY, to the extent permitted by applicable law.** See [GPLv3 sections 15–17](https://github.com/StochasticCactus/CactusMemory/blob/main/LICENSE).

## Install and run

Use a Python 3.12 environment.

```sh
python -m pip install cactusmemory
cactusmemory
```

Choose **Try sample library**, search for `entropy` and press Enter to open a result. To search your files, switch to **Settings → My library** and select a folder. Try `type:pdf "free energy"` or `lang:fortran histogram`.

![Search results for entropy in the sample library](https://raw.githubusercontent.com/StochasticCactus/CactusMemory/main/docs/screens/search-732.png)

Keyword search works offline. **Search by meaning** runs locally after an optional model download. The local index stores extracted text and paths without encryption. Set exclusions before adding sensitive folders.

[Privacy and data protection](https://github.com/StochasticCactus/CactusMemory/blob/main/PRIVACY.md) · [Installation and updates](https://github.com/StochasticCactus/CactusMemory/blob/main/docs/wiki/Installation.md) · [Search guide](https://github.com/StochasticCactus/CactusMemory/blob/main/docs/search.md) · [Report an issue](https://github.com/StochasticCactus/CactusMemory/issues)
