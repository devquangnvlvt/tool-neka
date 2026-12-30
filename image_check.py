"""Kiểm tra ảnh lỗi trong một kit: sai đuôi, cắt cụt, dư byte, sai CRC, file rỗng.

Chỉ đọc file, không sửa hay xóa gì. Đọc song song vì DATA_DIR thường nằm trên ổ mạng,
và nhớ kết quả theo (dung lượng, ngày sửa) để lần mở kit sau chỉ kiểm tra file đã đổi.
"""
import os
import re
import struct
import zlib
from concurrent.futures import ThreadPoolExecutor

MAX_WORKERS = 16
MAX_CACHE_ENTRIES = 200_000

# Đuôi file -> định dạng mà file đó phải có
EXT_FORMATS = {'.png': 'PNG', '.jpg': 'JPG', '.jpeg': 'JPG', '.webp': 'WEBP', '.gif': 'GIF'}

PART_PATTERN = re.compile(r"^\d+-\d+(?:-.*)?$")
MAIN_PATTERN = re.compile(r"^\d+\.[a-z]+$", re.IGNORECASE)
THUMB_PATTERN = re.compile(r"^thumb_\d+\.[a-z]+$", re.IGNORECASE)
NAV_PATTERN = re.compile(r"^nav\.[a-z]+$", re.IGNORECASE)

_cache = {}  # path -> (size, mtime_ns, reasons)


def detect_format(data):
    """Nhận dạng định dạng thật theo nội dung file (không theo đuôi)."""
    if data[:8] == b'\x89PNG\r\n\x1a\n': return 'PNG'
    if data[:3] == b'\xff\xd8\xff': return 'JPG'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP': return 'WEBP'
    if data[:6] in (b'GIF87a', b'GIF89a'): return 'GIF'
    if data[:2] == b'BM': return 'BMP'
    if data[4:8] == b'ftyp':
        return 'AVIF' if data[8:12] in (b'avif', b'avis') else 'HEIC'
    return None


def _check_png(data):
    view = memoryview(data)
    size = len(data)
    reasons, bad_crc = [], set()
    pos, complete = 8, False
    while pos + 12 <= size:
        length = struct.unpack_from('>I', data, pos)[0]
        end = pos + 12 + length
        if end > size:
            break
        chunk = data[pos + 4:pos + 8].decode('ascii', errors='replace')
        if zlib.crc32(view[pos + 4:end - 4]) != struct.unpack_from('>I', data, end - 4)[0]:
            bad_crc.add(chunk)
        if chunk == 'IEND':
            complete = True
            if size > end:
                reasons.append(f"Dư {size - end} byte sau cuối ảnh PNG")
            break
        pos = end
    if not complete:
        reasons.append("Ảnh PNG bị cắt cụt (thiếu phần cuối)")
    if bad_crc:
        reasons.append(f"Sai mã kiểm tra CRC ở {', '.join(sorted(bad_crc))}")
    return reasons


def _check_webp(data):
    declared = struct.unpack_from('<I', data, 4)[0] + 8
    size = len(data)
    if size < declared:
        return [f"Ảnh WebP bị cắt cụt (thiếu {declared - size} byte)"]
    if size > declared + (declared & 1):
        return [f"Dư {size - declared} byte sau cuối ảnh WebP"]
    return []


def _check_jpg(data):
    if data.rstrip(b'\x00').endswith(b'\xff\xd9'):
        return []
    if data.rfind(b'\xff\xd9') == -1:
        return ["Ảnh JPG bị cắt cụt (thiếu phần cuối)"]
    return ["Phần cuối ảnh JPG không chuẩn (cắt cụt hoặc dư byte)"]


CHECKERS = {'PNG': _check_png, 'WEBP': _check_webp, 'JPG': _check_jpg}


def inspect_image(data, ext):
    """Trả về danh sách lý do lỗi của một ảnh (rỗng nếu ảnh ổn)."""
    if not data:
        return ["File rỗng (0 byte)"]
    actual = detect_format(data)
    if actual is None:
        return ["Nội dung không phải file ảnh"]
    reasons = []
    if actual != EXT_FORMATS[ext.lower()]:
        reasons.append(f"Đuôi {ext} nhưng thực chất là ảnh {actual}")
    if actual in CHECKERS:
        reasons.extend(CHECKERS[actual](data))
    return reasons


def _list_dir(path):
    """Trả về (thư mục con, [(path, size, mtime_ns)]) của một thư mục."""
    dirs, files = [], []
    try:
        with os.scandir(path) as it:
            for entry in it:
                if entry.is_dir():
                    dirs.append(entry.path)
                elif os.path.splitext(entry.name)[1].lower() in EXT_FORMATS:
                    st = entry.stat()
                    files.append((entry.path, st.st_size, st.st_mtime_ns))
    except FileNotFoundError:
        pass  # Thư mục vừa bị đổi tên/xóa trong lúc quét
    return dirs, files


def _check_file(info):
    path, size, mtime = info
    cached = _cache.get(path)
    if cached and cached[0] == size and cached[1] == mtime:
        return path, cached[2]
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except FileNotFoundError:
        return path, None  # File vừa bị đổi tên/xóa trong lúc quét
    except OSError as e:
        return path, [f"Không đọc được file ({e.strerror or 'lỗi không rõ'})"]
    reasons = inspect_image(data, os.path.splitext(path)[1])
    if len(_cache) >= MAX_CACHE_ENTRIES:
        _cache.clear()
    _cache[path] = (size, mtime, reasons)
    return path, reasons


def _natural_key(s):
    return [(0, int(t), '') if t.isdigit() else (1, 0, t.lower()) for t in re.split(r'(\d+)', s)]


def _kind(segments):
    """Phân loại ảnh trong bộ phận X-Y: 'main' (n.ext), 'thumb', 'nav' hoặc None."""
    if len(segments) < 2 or not PART_PATTERN.match(segments[0]):
        return None
    name = segments[-1]
    if len(segments) == 2:
        if THUMB_PATTERN.match(name): return 'thumb'
        if NAV_PATTERN.match(name): return 'nav'
    return 'main' if len(segments) <= 3 and MAIN_PATTERN.match(name) else None


def scan_kit(kit_path):
    """Quét toàn bộ ảnh trong kit, trả về thống kê đuôi ảnh và danh sách file lỗi."""
    files = []
    with ThreadPoolExecutor(MAX_WORKERS) as pool:
        level = [kit_path]
        while level:
            next_level = []
            for dirs, found in pool.map(_list_dir, level):
                next_level.extend(dirs)
                files.extend(found)
            level = next_level
        results = [r for r in pool.map(_check_file, files) if r[1] is not None]

    formats = {'main': {}, 'thumb': {}, 'nav': {}}
    main_files = []  # (thư mục, tên file, đuôi)
    issues = []
    for path, reasons in results:
        rel = os.path.relpath(path, kit_path).replace('\\', '/')
        segments = rel.split('/')
        ext = os.path.splitext(rel)[1].lower().lstrip('.')
        kind = _kind(segments)
        if kind:
            formats[kind][ext] = formats[kind].get(ext, 0) + 1
        if kind == 'main':
            main_files.append(('/'.join(segments[:-1]), segments[-1], ext))
        if reasons:
            in_part = len(segments) > 1 and bool(PART_PATTERN.match(segments[0]))
            issues.append({
                "file": rel,
                "name": segments[-1],
                "part": segments[0] if in_part else None,
                "color": segments[1] if in_part and len(segments) > 2 else None,
                "reasons": reasons,
            })
    issues.sort(key=lambda i: _natural_key(i["file"]))

    # Ảnh gốc dùng đuôi khác với đuôi chính của bộ, gom theo thư mục
    counts = formats['main']
    main_ext = max(counts, key=counts.get) if counts else None
    odd = {}
    for folder, name, ext in main_files:
        if ext != main_ext:
            odd.setdefault((folder, ext), []).append(name)
    odd_files = [
        {"folder": folder, "ext": ext, "files": sorted(names, key=_natural_key)}
        for (folder, ext), names in sorted(odd.items(), key=lambda kv: _natural_key(kv[0][0]))
    ]
    return {
        "total": len(results),
        "formats": formats,
        "main_ext": main_ext,
        "odd_files": odd_files,
        "issues": issues,
    }
