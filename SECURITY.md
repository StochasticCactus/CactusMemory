# Security and privacy

Report vulnerabilities privately using [GitHub private vulnerability reporting](https://github.com/StochasticCactus/CactusMemory/security/advisories/new) when available. If it is disabled, ask the maintainer for a private channel without disclosing the issue publicly. Include the version, OS, impact and a minimal synthetic reproduction.

Do not attach real documents, models, index databases, settings, absolute paths, signed download URLs or full desktop screenshots. Redact account and machine identifiers. Please allow time to investigate before public disclosure.

## Scope

The active beta and current development branch are the focus of fixes. Particularly important issues include reads outside selected roots, stale results after cleanup, untrusted content execution, network disclosure, verification failures and unsafe changes to original files.

The application stores an unencrypted local index. Folder exclusions and sensitive filename checks are safeguards, not access control. Use a trusted profile and enable only the formats you want indexed. The optional model installer contacts Hugging Face after confirmation. Opening another application hands that program the original file. Clipboard contents may be accessible to other desktop applications.

See [privacy and data protection](PRIVACY.md) for storage, cleanup, external services and research involving personal data.
