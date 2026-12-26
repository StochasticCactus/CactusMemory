# Privacy and data protection

CactusMemory searches on your computer. The desktop app has no account service, telemetry or persistent query history. It does not send your indexed files, passages, search terms or vectors to the project maintainers. Anyone who can read your local index may be able to read text from your documents.

## What the app stores

| Location | Contents | How to manage it |
| --- | --- | --- |
| Local SQLite index | Paths, file metadata, extraction warnings, text passages, search terms derived from those passages and optional embeddings | Forget a folder, apply exclusions or use **Clear index** for the current library. Wait for cleanup to finish. |
| Local settings | Folder choices, exclusions, enabled formats, shortcuts and recent PDF positions | Remove folders you no longer need. Clearing the index also resets saved PDF positions. |
| Local model folder | Optional multilingual E5 model files | Remove the model in Settings to delete its files and cached vectors. Switching off meaning search alone keeps them. |

The app restricts access to the local profile using filesystem permissions. **CactusMemory does not encrypt its index.** A disconnected drive can leave searchable passages on the computer. Clearing entries leaves original files untouched and does not guarantee secure erasure from storage or backups. Uninstalling the app can leave the profile behind.

## When information can leave your computer

- **Model installation.** If you confirm a download, the app requests fixed model files from Hugging Face. The download service and its delivery providers can receive your IP address and request details. The request contains no documents or search terms. You can install a verified local copy instead.
- **Other applications.** Opening or revealing a file passes it or its location to another application. Clipboard managers may retain copied passages. Backup and sync tools can copy the profile independently.
- **Support.** GitHub issues and pull requests are public. Use synthetic examples and remove identifiers. Never attach your index, settings, original research files or unredacted screenshots. See [private reporting](SECURITY.md).

## Before indexing personal data

Choose the smallest folders you need. Apply exclusions first. Use a separate account on a shared computer, protect backups and consider disk encryption. File filters can miss sensitive content. If a project requires an encrypted index, exclude it unless your institution has approved the storage arrangements.

### Brazil’s LGPD

Extracting and storing text about identifiable people can count as processing even when everything happens locally. An individual’s exclusively private, non-economic use falls within the exception in Article 4(I). For exclusively academic purposes, Article 4(II)(b) preserves the requirements of Articles 7 and 11, including the rules for sensitive personal data.

For research or institutional work, check with the responsible institution which folders you may index, what legal basis applies, who may access the index and when to remove it. Do this before indexing identifiable participant records or health data. Local operation and the software warranty disclaimer do not establish compliance or waive legal obligations.

See the [consolidated LGPD](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm) and the [ANPD guide to academic use and research](https://www.gov.br/anpd/pt-br/centrais-de-conteudo/materiais-educativos-e-publicacoes/guia-orientativo-tratamento-de-dados-pessoais-para-fins-academicos-e-para-a-realizacao-de-estudos-e-pesquisas).
