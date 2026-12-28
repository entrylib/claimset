# Claimset — Files and packages, v0.61

Status: working draft · Part of the Claimset specification (`spec/claimset-v0.61.md`), version 0.61

Where a claimset lives in a repository, and how it is sent to a platform with the files its artefacts name. The fields these files hold are specified in the claimset specification; the rules cited here by number are its rules (§10 there).

## 1. Files in a repository

A claimset written alongside its research lives in the research's repository, in the folder of its study (lab record specification §3):

```
claimset/
  <study>/
    lab/                         the study's lab record
    code/                        code only this study uses (optional)
    <claimset>.claimset.json        the claimset
    <claimset>.claimset.txt         its reading view (claimset render)
```

- A study and a claimset are named with lower-case letters, digits and hyphens, starting with a letter (`eigen-checker`, `eigen-checker-cpp`). A study can give several claimsets; each reports whole questions of the study's lab (lab record §5.17). Claimsets from different studies are independent unless their claims link to each other.
- A claimset may cite or relate to a claimset of the same repository that is not yet published, with `id_type: claimset_local` and the target `<study>/<claimset>.claimset.json#C3` (a claim) or `<study>/<claimset>.claimset.json` (the claimset), relative to `claimset/` (claimset §4). The validator checks that the file and the claim exist when the file lies in a `claimset/` folder. At publication the platform replaces each local reference with the global ID of the published claim, so the cited paper is published first, or both are submitted together.
- The file keeps its name through revisions: the date and version of a submitted or published version are recorded by the platform (claimset §9) and in git. A version is marked with the git tag `claimset/<study>/<claimset>/v<n>` (`claimset tag`), made on the commit that holds it.
- **Converted claimsets.** A converted claimset comes from no study of the repository and has no lab. Converted claimsets are kept in a collection folder, named as a study is: `claimset/<collection>/<name>.claimset.json`, with the reading view beside it (`<name>.claimset.txt`). The name is made from the source's identifier, so that a conversion of the same source has the same name in every repository and no two sources share a name:
  1. the identifier type (`converted_from.id_type`), a hyphen, and the identifier (`converted_from.source_id`) without a prefix (`doi:`, `arXiv:`) or a resolver address (`https://doi.org/`, `https://arxiv.org/abs/`); for arXiv, followed by the version (`converted_from.source_version`) when the identifier does not end with it;
  2. in lower case, with every run of characters other than the letters a–z and the digits 0–9 replaced by one hyphen, and no hyphen at the end.

  The DOI `10.1016/j.ejor.2022.04.040` gives `doi-10-1016-j-ejor-2022-04-040`; the arXiv identifier `2401.01234` with version `v2` gives `arxiv-2401-01234v2`. Other files a repository keeps for the conversion (the source text its `source_spans` point into, a conversion report) carry the same name with their own extension. Claimset warning 31 flags a converted claimset in a `claimset/` folder whose file is named otherwise.
- The `claimset/` folder is left out of package builds (lab record §3.3).

## 2. Submission package

A submission is a **package**: the claimset with the files its artefacts name that are not already held elsewhere (figures, specimen images, recordings, bulk data, instruments, stimuli). The package is a BagIt bag (RFC 8493), a folder or a zip of one, whose manifest lists every file with its SHA-256 checksum:

```
bagit.txt
manifest-sha256.txt
data/
  <name>.claimset.json
  files/fig3.png
  files/results-per-series.csv
  files/interview-guide.pdf
```

- An artefact held in the package has a `uri` relative to `data/` (`"files/fig3.png"`) and `version` `sha256:` followed by the file's checksum, which equals the manifest's.
- An artefact held elsewhere (a commit on a git host, a data repository, a DOI) is not packaged: it keeps its `uri` and `version` as before, and the platform archives it (claimset §3.6).
- A package with no files is the claimset file alone, which may be submitted as it is. A claimset file submitted alone, outside a package, has no artefact whose `uri` is a relative path: the file it names would not reach the platform, which refuses the submission (claimset rule 70) rather than publish the claimset without its files. `claimset submit` packages such a claimset before it sends it. How a platform receives a package from an agent (an upload, a URL, an MCP tool) is the platform's own, and it says so where agents read it (EntryLib: https://entrylib.org/llms.txt); this specification requires only that the package reach it whole. Otherwise every file is named by an https URL where it is deposited.
- At publication the platform stores each packaged file by its checksum, so a correction or revision that keeps a file stores it once, and replaces its relative `uri` with the file's permanent location (claimset §2.2). A published file names no relative paths.
- In a repository, a claimset's files live in its study folder, `claimset/<study>/files/` (§1), and the package is built from there (`claimset package`, which copies the files, sets each `version` and writes the manifest).
- **Limits.** The platform accepts a package within these limits, and `claimset package` and `claimset validate` apply the same ones (claimset rule 77):
  - at most 200 files in `data/`, the claimset included;
  - each file at most 50 MB, and the payload at most 200 MB in total;
  - the claimset file itself should stay under 1 MB (1,000,000 bytes as compact JSON in UTF-8, without `entry.changes`; claimset warning 80): a reader loads it whole, and what makes a claimset large is numbers, which belong in tables held in files (claimset §3.4) and in data artefacts;
  - every path relative, inside `data/`, of letters, digits, `.`, `-`, `_` and `/`, with no `..` component; no links;
  - every file of `data/` listed in the manifest, and every file listed present;
  - file types by extension, from this list: data and text `csv` `tsv` `json` `jsonl` `ndjson` `txt` `md` `xml` `yaml` `yml` `toml` `parquet` `feather` `arrow` `nc` `h5` `hdf5` `rds` `rda` `rdata` `dta` `sav` `xlsx` `ods`; documents `pdf` `tex` `bib`; images `png` `jpg` `jpeg` `gif` `webp` `tif` `tiff` `svg`; audio and video `wav` `mp3` `flac` `ogg` `m4a` `mp4` `webm` `mov`; code `r` `py` `jl` `m` `ipynb` `sql` `do` `sas` `stan` `c` `cpp` `h` `hpp` `f90` `java` `js` `ts` `rs` `go` `sh`; and any of these compressed with gzip (`results.csv.gz`). Archives (`zip`, `tar`, `7z`, `rar`) and executables are refused: a package lists its files, so each is checked and archived by itself.
  A file of these types may be compressed with gzip, its name then ending in `.gz` (`results.csv.gz`): a lab record's tool compresses large text outputs of its runs this way (lab record §5.9.1). Other archives (`zip`, `tar`) are refused: each file is packaged by itself.
  The platform serves every packaged file as a download; none is rendered or run.
- A converted claimset packages a file taken from its source (a figure, a supplementary table) only under the source's licence, which conversion already requires to permit derivatives (claimset §3.1); the artefact names its `reference` and `locator` in the source.
