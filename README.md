# Compression benchmark: gzip, Brotli, Zstandard and more on real homepages

gzip, libdeflate, Brotli, Zstandard (with and without a dictionary), LZ4, bzip2 and xz at 50 settings, on 2,000 small-business homepages, 100 MB of JSON lines and a 27 MB tar of Python source. Every output was decompressed and checked, and every setting ran three times.

Write-up and conclusions: **[Zstd vs Brotli vs Gzip: I Compressed 2,000 Real Homepages](https://scriptxeno.github.io/posts/zstd-vs-brotli-vs-gzip/)** (ScriptXeno).

## Headline results (web pages)

| Codec and level | Total ratio | Median page | Compress | Decompress |
|---|---|---|---|---|
| gzip 6 | 5.33 | 20.5 KB | 52 MB/s | 421 MB/s |
| Brotli 5 | 6.42 | 18.4 KB | 51 MB/s | 514 MB/s |
| Brotli 11 | 7.16 | 16.5 KB | 0.5 MB/s | 450 MB/s |
| Zstandard 3 | 5.70 | 21.1 KB | 277 MB/s | 1,121 MB/s |
| Zstandard 3 with dictionary | 6.07 | 18.6 KB | 227 MB/s | 1,097 MB/s |
| Zstandard 19 | 6.60 | 18.4 KB | 1.1 MB/s | 1,062 MB/s |

Speeds are the best of three rounds on one thread of an Intel i7-4600U (2013). Compare them with each other, not with your server. The laptop was shared with other jobs, so treat speed gaps under about 2 times as a tie.

## Files

| File | What it is |
|---|---|
| `results.jsonl` | Round 1: one line per data set, codec and level (145 lines) |
| `rounds.jsonl` | Rounds 2 and 3, run in random order (290 lines). Sizes match round 1 exactly |
| `bench.py` | The benchmark. Linux, Python 3, the system's compression libraries through ctypes |
| `rerun.py` | Runs rounds 2 and 3 and checks the sizes against round 1 |

Each line holds: `corpus` (pages, json, code), `codec`, `level`, `files`, `in` and `out` (bytes), `ratio` (in ÷ out over all files), `median_ratio` and `median_out` (per file), `compress_s` and `decompress_s` (CPU seconds, best pass), `passes`, `spread` (slowest ÷ fastest pass) and `peak_kb` (the process's peak memory, which includes the loaded data; subtract the `none` row). Speed in MB/s is `in / 1e6 / compress_s`. For the published numbers, take the lowest `compress_s` across the three rounds.

## Run it on your own data

```bash
sudo apt install libzstd1 libbrotli1 liblz4-1 libdeflate0   # Debian and Ubuntu
mkdir -p data/pages && cp /path/to/your/html/* data/pages/  # one file per page
mkdir -p data/train && cp /path/to/other/html/* data/train/ # optional, a few hundred pages, for the dictionary
python3 bench.py prepare   # trains the dictionary, builds data/code from your Python install
python3 bench.py all       # resumable; writes results.jsonl
python3 rerun.py           # optional: two more rounds
```

Put any JSON-lines file at `data/json` to include that test. Data sets you don't provide are skipped.

## What isn't here

The 2,000 pages and the list of sites. They were fetched for a separate study, and we don't publish the sites from our studies. The pages were drawn at random from 20,000 small-business homepages fetched on 4 and 5 December 2026: HTML answers from 1 KB to 5 MB, exact duplicates removed, median 108 KB, 430 MB in all. The dictionary was trained on 1,000 different pages from the same crawl.

## Versions

Debian 13, Python 3.13.5, zlib 1.3.1, libdeflate 1.23, Brotli 1.1.0 (window 22), Zstandard 1.5.7, LZ4 1.10.0, liblzma 5.8.1, bzip2 1.0.8. Run on 17 and 18 December 2026.

## Licence

Code and results: MIT. Made by [ScriptXeno](https://scriptxeno.github.io).
