# Antivirus reports on the Windows build

Some vendors flag the Windows build. The numbers below are the ones measured on
29 December 2026 against the files that shipped in v0.2.6, and they are the
whole picture: the folder build is flagged too.

| File | SHA-256 | Size | VirusTotal |
| --- | --- | --- | --- |
| `CursorisKey-win-0.2.6.exe` (one file) | `ffa502e75c856d58ddfced4ae2ad7cf3c19f5c367a590352358f8adbeba319ef` | 20,143,907 B | 3 of 70 |
| `CursorisKey.exe` inside the folder build | `adc39df1b7fbc7135da49cc3be318d30b78832d4155eb1820d1b5b2519cda9c4` | 2,993,269 B | 3 of 70 |
| `CursorisKey-win-0.2.6-folder.zip` | `a16fd8124dfb831319f293e7f147a69b500447db67a086cf497ca796c631563a` | 19,767,583 B | 0 of 65 |

- One file: https://www.virustotal.com/gui/file/ffa502e75c856d58ddfced4ae2ad7cf3c19f5c367a590352358f8adbeba319ef
- The executable inside the folder: https://www.virustotal.com/gui/file/adc39df1b7fbc7135da49cc3be318d30b78832d4155eb1820d1b5b2519cda9c4
- The zip: https://www.virustotal.com/gui/file/2c489c85c7534b0347c219c53f49966dcff826b95a8b8cc63ec0521b4f727993

The zip showing zero is not a clean bill of health: VirusTotal scans the archive
and does not run the executable inside it. Scanned on its own, that executable
scores the same 3 of 70 as the one-file build. The vendors differ, which is what
heuristics look like: Microsoft `Trojan:Win32/Wacatac.C!ml`, SecureAge
`Malicious`, and either Bkav Pro or Skyhigh SWG depending on the shape.

Each release publishes `SHA256SUMS.txt`, so the hash of the file you actually
downloaded can be checked against the release page before scanning it.

## Why a build like this gets flagged

- The Windows file is a PyInstaller bundle: it carries a Python interpreter and
  unpacks it at start-up. That pattern is also used by malware, so heuristic
  engines score it. The same detections appear on 0.2.4, 0.2.5 and 0.2.6, so
  nothing in a recent release introduced them.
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

## If Windows blocks it

Windows Defender can remove the file before it ever runs. These steps are also
in the app's Help screen, so the person hitting the warning has them at hand.

1. **SmartScreen warning on the downloaded file:** click **More info**, then
   **Run anyway**.
2. **Defender removed or blocked it:** open **Windows Security**, go to
   **Virus and threat protection**, then **Protection history**. Find the
   CursorisKey item, open **Actions** and choose **Allow on device**.
3. **Still blocked:** use the folder build (`CursorisKey-win-<version>-folder.zip`)
   instead. Unzip it and run `CursorisKey.exe` from inside the folder. It is the
   same program and it is flagged by the same class of heuristics, but a folder
   that is already unpacked avoids the self-extracting step some engines react
   to.
4. **Report it as a false positive.** Microsoft takes these at
   <https://www.microsoft.com/en-us/wdsi/filesubmission>: choose **Software
   developer**, upload the file, and say it is an open-source keyboard cursor
   tool built with PyInstaller. The form needs a Microsoft account sign-in. The
   same page handles other vendors' reports through their own portals.

## What is still open

- Code signing: not done. Azure Artifact Signing (formerly Trusted Signing) is
  USD 9.99/month for up to 5,000 signatures, and it needs identity validation
  before the first signature. A signed build is the only route that removes the
  warnings rather than documenting them.
- Vendor false-positive reports: not submitted. The Microsoft form needs a
  Microsoft account, so it has to be sent under the project owner's account.
- Detection counts move as vendors update their engines. The numbers above are
  dated; re-scan the published file before quoting them.

## What we will not do

We will not tell users to turn off their antivirus. If a scanner flags the
download, the honest options are: allow it on the device as above, check the
hash against `SHA256SUMS.txt`, build from source, or wait for a signed build.
