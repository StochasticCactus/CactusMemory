# Searching a research library

Type a query into the main window. Try these with your own indexed folders.

| Query | Result |
| --- | --- |
| `type:pdf "statistical mechanics"` | The literal phrase on one physical PDF page |
| `lang:fortran histogram` | Histogram matches in Fortran sources |
| `path:"umbrella sampling" "force constant"` | A phrase inside a path containing those words |
| `ext:py WHAM -path:archive` | Python files outside paths containing archive |
| `type:code "numerical integration"` | An exact phrase in source files |
| `-type:pdf membrane curvature` | Non-PDF matches |
| `after:2025-01-01 before:2026-01-01 entropy` | Files modified in 2025 |
| `date:2025-01-01` | Files modified on one local calendar day |
| `type:gromacs pull-coord1-k` | Simulation inputs containing a parameter |
| `code:true -deprecated` | Code sources without that substring in indexed passages, titles or filenames |

Filters combine with AND. Use a leading minus to invert a filter. Type and language refer to the format name or extension. Code covers source files and SLURM scripts. A notebook is its own format. Paths use case- and accent-insensitive substrings. `exclude:old` means `-path:old`. Dates use the cached modification time, including the start day and excluding the end day. For a literal search that looks like a filter, quote it. Filters alone return the first passage of each matching file in path order, up to 50 files. With meaning enabled, only the search text goes to E5. Quoting the entire text requests a literal search.

## How multiword searches are ranked

With **Search by meaning** enabled, the final ranking favors passages near the top of the model's results. It gives extra credit for covering more of the words in your query. For example, a passage containing `átomo` and `sólido` can get credit for `átomos` and `sólidos`. This handles some regular plurals in the ranking step. It does not expand the initial keyword search.

One other distinct passage can help a source move up the list. Open **+N** to see the other matches. Exact filenames and titles keep priority. Quoting the entire query still bypasses semantic ranking. The change uses the existing index and model.

## Choosing formats

Settings → File formats → Apply formats changes both the sample and personal libraries. Disabling a format deletes its cached results, even during pause. Enabling it takes effect on the next scan. The original PDF, Markdown, plain text, LaTeX, Jupyter, Python, C, C++, Rust, Shell and Fortran formats start enabled. Hover over each checkbox to see its extensions.

Additional opt-in formats include GROMACS (MDP, TOP, ITP, XVG), SLURM, BibTeX, RIS, Julia, R, MATLAB, Java, Go, JavaScript, CSV, TSV, YAML, JSON, TOML and INI. Check exclusions before adding configuration files. Secrets can occur in ordinary filenames.

Word DOCX, OpenDocument ODT, RTF, UTF-8 HTML and EPUB provide plain-text previews. Line numbers refer to the extracted text. EPUB sections use archive filename order. Layout, images, footnotes and reading order can differ from a native viewer. Document files have a 64 MiB cap with up to 16 MiB of source or expanded text and 2,000 sections. No OCR is performed.

## Reading and opening

Enter opens a read-only preview. Reveal opens the file manager. More copies the path or original passage, opens the default application or jumps to a line or page when a supported viewer is detected. Line jumps use Kate, gedit or VS Code. Page jumps use Okular or Evince. The generic opener refuses executable files. External applications have their own privacy and editing behavior.

In a PDF, use Pages for thumbnails, the page number to jump, Citation to return, and Text to select and copy plain text. Find highlights literal occurrences. Previous and Next wrap around. Accents, line breaks and PDF font encoding can affect highlighting. A semantic result can have no literal match. The reader always starts at the cited page. Resume returns to the last different page you visited. Settings stores at most 50 page numbers keyed by hashed file fingerprints. Applying exclusions or formats, forgetting a folder or clearing the index resets these positions.

## Understanding progress

Settings reports files (including unreadable entries), passages, unique cached vectors, database size, model size, warnings and the last scan. Skipped counts regular files encountered but not selected. Unvisited folders are excluded from the count. The database size includes free SQLite pages and excludes temporary transaction files. Semantic progress covers unique vectors missing at the start of that pass. File warnings show up to 50 affected paths. Reconnect an offline folder and choose Refresh. If an original changes, refresh before opening the result again.

## While a search is running

With meaning search enabled, filenames and keyword matches appear first. **Checking meaning…** indicates that the app is still looking for related passages. A new query supersedes the old one. Selecting with the arrow keys, scrolling or opening a result stops the pending reranking so the selected source stays in place. To expand the current source, click **+N** or press Alt+Right. Quoted searches and filter-only searches skip the model.

One local process loads E5 on demand. Turning off Search by meaning releases it. Hiding the window drops the temporary vector cache. Those actions leave the saved index and model files intact.
