# Settings and troubleshooting

**Folder scope.** Add comma-separated Git-style exclusions such as `private/, *.draft.md` and press Apply exclusions. You can do this before choosing a folder. Nested .gitignore files inside the selected roots apply. Hidden entries, symbolic links, known build directories and common secret filenames are skipped. These safeguards cannot detect every secret. Check the indexed formats and choose narrow roots.

**Offline drives.** Cached results can remain searchable when a drive is absent. Reconnect and refresh to open a source. Disabling a format, forgetting a folder or applying exclusions removes the affected cached content even while paused. If cleanup fails, restore write access and restart. Deleting index rows does not securely erase the disk.

**Meaning search.** In Settings, enable Search by meaning and confirm the 488 MB download. Cancel or retry there. To install offline, select a directory containing `tokenizer.json` and `onnx/model.onnx` from the [pinned revision](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3). The app verifies file sizes and SHA-256 hashes. Weak matches may be omitted. Try a filename or a quoted phrase. Removing the model also clears cached vectors.

**Missing text.** Refresh after edits and inspect the warning list. Password-protected PDFs, pages with no selectable text and invalid encodings can prevent extraction. Notebook outputs are ignored. Plain-text files must use UTF-8. Check [limits and counters](../search.md).

**Background and shortcuts.** While open pauses work when the window is hidden. In background keeps indexing while the app runs. No login item is installed. If a shortcut conflicts or the desktop denies permission, choose a different combination or assign the launcher in system settings. A headless Wayland check cannot establish GNOME portal approval on your desktop.
