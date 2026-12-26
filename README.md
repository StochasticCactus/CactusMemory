# CactusMemory

**Find the page, notebook cell or line of code you remember.** CactusMemory searches scientific libraries on Linux and macOS. It runs on your computer and returns passages from your original files.

![CactusMemory showing four sample sources for entropy](docs/screens/search-732.png)

**CactusMemory comes with ABSOLUTELY NO WARRANTY, to the extent permitted by applicable law.** See [GPLv3 sections 15–17](LICENSE).

## Install with pip

In a **Python 3.12** environment on Linux x86-64 or Apple silicon macOS, install the current GitHub version and start the app.

```sh
python -m pip install https://github.com/StochasticCactus/CactusMemory/archive/refs/heads/main.zip
cactusmemory
```

The command works without a local checkout or installer script. [Create a Conda environment or update an existing installation](docs/wiki/Installation.md).

## Try it

Choose **Try sample library** and search for `entropy`. Select a result with the arrow keys and press Enter. Escape returns to the same result. Use **Settings → My library** to switch back, then select your own folders.

| Try this query | Find |
| --- | --- |
| `type:pdf "free energy"` | The exact phrase on a PDF page |
| `lang:fortran histogram` | A routine or comment in Fortran |
| `path:umbrella -path:archive "force constant"` | A parameter in an active project |
| `ext:py compute_pmf` | A Python symbol |
| `área sob a curva` | Related passages across languages with optional meaning search |

Open the [wiki](docs/wiki/Home.md) for setup and troubleshooting, or read the [search guide](docs/search.md) for syntax and file formats.

## Desktop beta

The beta targets **Linux x86-64** and **Apple silicon macOS**. Check [release status](PROGRESS.md) before downloading a build. The macOS app has no Developer ID signature or notarization.

- On Linux, extract the whole archive into a permanent folder. Run the executable inside it. To install a desktop entry and command, run `sh install.sh` there.
- On macOS, extract the ZIP and open CactusMemory.app. If Gatekeeper blocks it, use pip as shown above.
- When updating, first choose **Settings → Quit CactusMemory**. Extract into a fresh folder. The profile is stored separately. Rerun the Linux installer to update your launcher.

## What stays local

Choose folders explicitly. The local SQLite index stores **unencrypted** text, paths and optional vectors. Apply exclusions before indexing sensitive material. Enabling more file formats can expose configuration data to search. Clearing cached entries leaves originals untouched. The app has no accounts, telemetry or query log.

Keyword search works offline. **Search by meaning** optionally installs a [pinned multilingual E5 model](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3) after confirmation. Indexing and search run locally. You can also install a verified local copy. See [privacy and data protection](PRIVACY.md) for model downloads, external viewers, retention and Brazil’s LGPD.

## Development

See [contributing](CONTRIBUTING.md), [security](SECURITY.md), [benchmarks](docs/verification.md), [release instructions](docs/release.md) and the [roadmap](ROADMAP.md). To cite the software, use [CITATION.cff](CITATION.cff).

CactusMemory is offered under [GPLv3](LICENSE). See [third-party notices](THIRD_PARTY.md) for dependency terms.
