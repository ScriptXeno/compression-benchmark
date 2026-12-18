"""Compression benchmark: gzip, libdeflate, Brotli, Zstandard, LZ4, xz and bzip2 at every useful level.

Put your data in data/ first:
  data/pages/   one HTML file per page; each is compressed on its own, as a web server does
  data/train/   optional: other pages, used to train a Zstandard dictionary for the zstd-dict tests
  data/json     optional: any JSON-lines file (we used 100 MB of PyPI package metadata)
  data/code     built by `prepare` from this machine's Python standard library sources
Times are CPU time of the thread, the best of three passes; every output is decompressed and compared.
One process per test, resumable: results.jsonl holds one line per corpus, codec and level. Linux only.
   python3 bench.py prepare | all | one CORPUS CODEC LEVEL
Results for 2,000 small-business homepages: https://scriptxeno.github.io/posts/zstd-vs-brotli-vs-gzip/"""
import bz2, ctypes as C, glob, json, lzma, os, resource, statistics, subprocess, sys, tarfile, time, zlib
P, Z = C.c_void_p, C.c_size_t
HERE = os.path.dirname(os.path.abspath(__file__))


def lib(name, **f):
    l = C.CDLL(name)
    for k, (r, *a) in f.items(): g = getattr(l, k); g.restype = r; g.argtypes = a
    return l


B, I = C.c_char_p, C.c_int


def codec(name, lv):
    """(compress, decompress), each bytes -> bytes; the C calls write into one buffer made beforehand"""
    out = C.create_string_buffer(CAP); raw = lambda n: C.string_at(out, n)
    if name == 'none': return (lambda b: b), (lambda b, n: b)
    if name == 'gzip': return (lambda b: zlib.compress(b, lv, 31)), (lambda b, n: zlib.decompress(b, 31, n))
    if name == 'bzip2': return (lambda b: bz2.compress(b, lv)), (lambda b, n: bz2.decompress(b))
    if name == 'xz': return (lambda b: lzma.compress(b, preset=lv)), (lambda b, n: lzma.decompress(b))
    if name == 'libdeflate':
        l = lib('libdeflate.so.0', libdeflate_alloc_compressor=(P, I), libdeflate_gzip_compress=(Z, P, B, Z, P, Z),
                libdeflate_alloc_decompressor=(P,), libdeflate_gzip_decompress=(I, P, B, Z, P, Z, P))
        c, d = l.libdeflate_alloc_compressor(lv), l.libdeflate_alloc_decompressor()
        def de(b, n): assert l.libdeflate_gzip_decompress(d, b, len(b), out, CAP, C.byref(Z())) == 0; return raw(n)
        return (lambda b: raw(l.libdeflate_gzip_compress(c, b, len(b), out, CAP))), de
    if name == 'brotli':
        e = lib('libbrotlienc.so.1', BrotliEncoderCompress=(I, I, I, I, Z, B, P, P)); d = lib('libbrotlidec.so.1', BrotliDecoderDecompress=(I, Z, B, P, P))
        def co(b): n = Z(CAP); assert e.BrotliEncoderCompress(lv, 22, 0, len(b), b, C.byref(n), out); return raw(n.value)
        def de(b, _): n = Z(CAP); assert d.BrotliDecoderDecompress(len(b), b, C.byref(n), out) == 1; return raw(n.value)
        return co, de
    if name in ('zstd', 'zstd-dict'):
        l = lib('libzstd.so.1', ZSTD_compress=(Z, P, Z, B, Z, I), ZSTD_decompress=(Z, P, Z, B, Z), ZSTD_isError=(C.c_uint, Z), ZSTD_createCCtx=(P,),
                ZSTD_createDCtx=(P,), ZSTD_createCDict=(P, B, Z, I), ZSTD_createDDict=(P, B, Z), ZSTD_compress_usingCDict=(Z, P, P, Z, B, Z, P),
                ZSTD_decompress_usingDDict=(Z, P, P, Z, B, Z, P))
        def ok(n): assert not l.ZSTD_isError(n); return raw(n)
        if name == 'zstd': return (lambda b: ok(l.ZSTD_compress(out, CAP, b, len(b), lv))), (lambda b, n: ok(l.ZSTD_decompress(out, CAP, b, len(b))))
        D = open(HERE + '/data/pages.dict', 'rb').read(); cc, dc = l.ZSTD_createCCtx(), l.ZSTD_createDCtx()
        cd, dd = l.ZSTD_createCDict(D, len(D), lv), l.ZSTD_createDDict(D, len(D))
        return (lambda b: ok(l.ZSTD_compress_usingCDict(cc, out, CAP, b, len(b), cd))), (lambda b, n: ok(l.ZSTD_decompress_usingDDict(dc, out, CAP, b, len(b), dd)))
    if name in ('lz4', 'lz4hc'):
        l = lib('liblz4.so.1', LZ4_compress_default=(I, B, P, I, I), LZ4_compress_HC=(I, B, P, I, I, I), LZ4_decompress_safe=(I, B, P, I, I)); m = min(CAP, 2**31 - 1)
        co = (lambda b: raw(l.LZ4_compress_default(b, out, len(b), m))) if name == 'lz4' else (lambda b: raw(l.LZ4_compress_HC(b, out, len(b), m, lv)))
        return co, (lambda b, n: raw(l.LZ4_decompress_safe(b, out, len(b), m)))
    raise SystemExit(name)


TESTS = [('none', 0), ('lz4', 1), ('lz4hc', 9), ('lz4hc', 12), *(('gzip', i) for i in range(1, 10)), *(('libdeflate', i) for i in (1, 6, 9, 12)),
         *(('brotli', i) for i in range(12)), *(('zstd', i) for i in (1, 2, 3, 5, 7, 9, 12, 15, 17, 19, 22)), ('bzip2', 1), ('bzip2', 9),
         *(('xz', i) for i in (0, 1, 3, 6, 9))]
DICT = [('zstd-dict', i) for i in (1, 3, 9, 19)]


def load(corpus):
    if corpus != 'pages': return [open(f'{HERE}/data/{corpus}', 'rb').read()]
    return [open(f, 'rb').read() for f in sorted(glob.glob(HERE + '/data/pages/*'))]


def one(corpus, name, lv, passes=3):
    global CAP
    items = load(corpus); CAP = int(max(map(len, items)) * 1.2) + 2**20; co, de = codec(name, lv); size = sum(map(len, items)); ct, dt = [], []
    for p in range(passes):
        t = time.thread_time(); z = [co(b) for b in items]; ct.append(time.thread_time() - t)
        t = time.thread_time()
        for b, c in zip(items, z):
            if name != 'none': de(c, len(b))
        dt.append(time.thread_time() - t)
        if ct[0] > 900: break  # the slowest levels: one pass is long enough to be steady
    assert all(de(c, len(b)) == b for b, c in zip(items, z)), 'round trip'
    r = [len(b) / len(c) for b, c in zip(items, z)]
    return {'corpus': corpus, 'codec': name, 'level': lv, 'files': len(items), 'in': size, 'out': sum(map(len, z)), 'ratio': round(size / sum(map(len, z)), 4),
            'median_ratio': round(statistics.median(r), 4), 'median_out': statistics.median(map(len, z)), 'compress_s': round(min(ct), 4),
            'decompress_s': round(min(dt), 4), 'passes': len(ct), 'spread': round(max(ct) / min(ct), 3) if min(ct) else None,
            'peak_kb': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}


def prepare():
    D = HERE + '/data'; os.makedirs(D, exist_ok=True)
    train = [open(f, 'rb').read()[:200_000] for f in sorted(glob.glob(D + '/train/*'))]
    if train:
        l = lib('libzstd.so.1', ZDICT_trainFromBuffer=(Z, P, Z, B, P, C.c_uint), ZDICT_isError=(C.c_uint, Z)); buf = C.create_string_buffer(112_640)
        n = l.ZDICT_trainFromBuffer(buf, 112_640, b''.join(train), (Z * len(train))(*map(len, train)), len(train))
        if l.ZDICT_isError(n): print(f'no dictionary: {len(train)} pages in data/train is too few (we used 1,000)'); train = []
        else: open(D + '/pages.dict', 'wb').write(buf.raw[:n])
    with tarfile.open(D + '/code', 'w') as t:
        for p in sorted(glob.glob('/usr/lib/python3*/**/*.py', recursive=True)): t.add(p)
    pages = [os.path.getsize(f) for f in glob.glob(D + '/pages/*')]
    print('pages', len(pages), 'median', statistics.median(pages) if pages else 0, 'dictionary', bool(train), 'code', os.path.getsize(D + '/code'))


def everything():
    f = HERE + '/results.jsonl'; done = {(r['corpus'], r['codec'], r['level']) for r in map(json.loads, open(f))} if os.path.exists(f) else set()
    D = HERE + '/data'
    for c in ('pages', 'json', 'code'):
        if not (glob.glob(D + '/pages/*') if c == 'pages' else os.path.exists(f'{D}/{c}')): print('no data for', c, '- skipped'); continue
        for n, lv in TESTS + (DICT if c == 'pages' and os.path.exists(D + '/pages.dict') else []):
            if (c, n, lv) in done: continue
            p = subprocess.run([sys.executable, '-I', __file__, 'one', c, n, str(lv)], capture_output=True, text=True)
            if p.returncode: print(time.strftime('%F %T'), c, n, lv, 'FAILED', p.stderr[-300:], flush=True); continue
            with open(f, 'a') as o: o.write(p.stdout)
            r = json.loads(p.stdout); print(time.strftime('%F %T'), c, n, lv, 'ratio', r['ratio'], 'MB/s', round(r['in'] / 1e6 / max(r['compress_s'], 1e-9), 1), flush=True)
    open(HERE + '/DONE', 'w').close()


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'one': print(json.dumps(one(a[1], a[2], int(a[3]))))
    else: {'prepare': prepare, 'all': everything}[a[0]]()
