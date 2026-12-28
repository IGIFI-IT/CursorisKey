# Antivirus reports on the Windows build

Some vendors flag `CursorisKey-windows-x86_64.exe`. QA recorded a VirusTotal
result of **3 of 70** engines (Bkav Pro, DeepInstinct, SecureAge) for a file with
the SHA-256 `25ea8e44f1df7d0d7f85d3b82e743793dd66c2b74d483ced8e6a3fc1a2068ca6`.

That hash is **not** the file from the current release. Each release publishes
`SHA256SUMS.txt`, so the hash of the file you actually downloaded can be checked
against the release page before scanning it.

## Why a build like this gets flagged

- The Windows file is a PyInstaller one-file bundle: it unpacks a Python
  interpreter and our code into a temporary folder at start-up. That pattern is
  also used by malware, so heuristic engines score it.
- The file is not code signed. Signing needs a certificate the project does not
  have yet.
- The program is new and rare, and reputation-based engines flag what they have
  not seen.

None of this is a diagnosis of any single vendor's detection; it is the list of
properties a scanner reacts to.

## What the build does about it

- **No UPX.** The build passes `--noupx`, so the executable is not compressed
  with a packer that many engines treat as suspicious.
- **Real file properties.** The executable carries product name, company,
  copyright and the release version on the Details tab (see
  `scripts/windows_version.py`), so it identifies itself instead of looking
  anonymous.
- **Published checksums.** Every release includes `SHA256SUMS.txt`.
- **A build anyone can repeat.** `python scripts/build_binary.py` on Windows
  produces the same kind of file from the source in this repository, so the
  binary can be rebuilt and compared rather than trusted blindly.

## What is still open

- Code signing and notarisation: not done, needs a certificate.
- Vendor false-positive reports: not submitted. Each vendor has its own form and
  they want a sample plus an explanation; this needs the project owner to send
  them under the project's name.
- A fresh VirusTotal scan of the current release: not run for this release. We
  do not claim any detection count until a scan of the exact published file has
  been recorded here.

## What we will not do

We will not tell users to turn off their antivirus. If a scanner flags the
download, the honest options are: check the hash against `SHA256SUMS.txt`, build
from source, or wait for a signed build.
