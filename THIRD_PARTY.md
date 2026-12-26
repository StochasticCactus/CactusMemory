# Runtime and distribution review

Review the [locked versions and hashes](requirements-dev.txt) for each release. Wheels and system libraries can include components with their own terms. This inventory records direct dependencies and selected distribution components. It is not an exhaustive clearance of every native component.

| Component | License information | Use |
| --- | --- | --- |
| PySide6, Shiboken6, Qt | [Qt for Python terms and notices](https://doc.qt.io/qtforpython-6/licenses.html), [Qt PDF](https://doc.qt.io/qt-6/qtpdf-index.html) | Desktop and PDF reader. Check the LGPLv3 option and notices for each shipped module, including PDFium. |
| pypdf, striprtf | BSD-3-Clause | PDF and RTF extraction |
| defusedxml | Python Software Foundation license | XML extraction |
| pathspec, certifi | MPL-2.0 | Exclusions and CA roots |
| dbus-next, python-xlib | MIT, LGPL-2.0-or-later respectively | Linux shortcut adapters |
| NumPy | BSD-3-Clause and bundled licenses | Vector retrieval. Review bundled BLAS and compiler runtimes. |
| ONNX Runtime, Tokenizers | MIT and Apache-2.0 respectively | Optional local inference. Review the ONNX third-party notices. |
| CPython | [Python license and notices](https://docs.python.org/3/license.html) | Embedded runtime |
| PyInstaller | [GPL with bootloader exception](https://pyinstaller.org/en/stable/license.html) | Build tool and frozen launcher |
| multilingual-e5-small | [MIT model card and revision](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3) | Optional separate download, excluded from packages |

The project license covers original CactusMemory code. Third-party components retain their own terms. The packaging script copies license files supplied by the installed distributions, Python notices, this review and a dependency inventory under notices in the runtime resources. The inventory follows installed dependency metadata for this platform, starting from CactusMemory and PyInstaller. It can include dependencies omitted from the frozen application. The accompanying pins describe the reference build.

Before public binary distribution, compare each platform's actual libraries against its inventory. Supply missing notices, including [Qt third-party attributions](https://doc.qt.io/qt-6/licenses-used-in-qt.html), and provide the corresponding source for covered components alongside application source and build scripts. Check replacement and relinking with the distributed libraries, especially for a signed macOS build. See [GNU GPLv3 section 6](https://www.gnu.org/licenses/gpl-3.0.html#section6). Keep the beta draft private until this review is complete.
