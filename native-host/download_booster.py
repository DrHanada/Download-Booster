#!/usr/bin/env python3
import json
import os
import shutil
import struct
import sys
import tempfile
import threading
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

HOST_NAME = "download_booster"
MAX_SIZE = 16 * 1024 * 1024


def read_message():
    raw = sys.stdin.buffer.read(4)
    if len(raw) != 4:
        return None
    length = struct.unpack("=I", raw)[0]
    if length > MAX_SIZE:
        raise ValueError("message too large")
    payload = sys.stdin.buffer.read(length)
    if len(payload) != length:
        raise ValueError("invalid message length")
    return json.loads(payload.decode("utf-8"))


def send_message(message):
    payload = json.dumps(message, ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("=I", len(payload)))
    sys.stdout.buffer.write(payload)
    sys.stdout.buffer.flush()


def safe_filename(url, headers):
    disposition = headers.get("Content-Disposition", "")
    marker = "filename="
    if marker in disposition:
        name = disposition.split(marker, 1)[1].strip('"; ')
        if name:
            return os.path.basename(name)

    name = os.path.basename(urllib.parse.urlparse(url).path)
    return name or "download"


def validate_url(url):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("only HTTP and HTTPS URLs are allowed")
    if not parsed.netloc:
        raise ValueError("invalid URL")


def probe(url):
    validate_url(url)
    request = urllib.request.Request(url, headers={"User-Agent": "Download-Booster/0.1"}, method="HEAD")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            headers = response.headers
            status = response.status
    except urllib.error.HTTPError as error:
        if error.code not in (405, 501):
            raise
        request = urllib.request.Request(url, headers={"User-Agent": "Download-Booster/0.1"}, method="GET")
        request.add_header("Range", "bytes=0-0")
        with urllib.request.urlopen(request, timeout=20) as response:
            headers = response.headers
            status = response.status

    accept_ranges = headers.get("Accept-Ranges", "").lower()
    length_header = headers.get("Content-Length")
    length = int(length_header) if length_header and length_header.isdigit() else None
    etag = headers.get("ETag")
    last_modified = headers.get("Last-Modified")
    return status, headers, accept_ranges, length, etag, last_modified


def test_range_support(url):
    request = urllib.request.Request(url, headers={
        "User-Agent": "Download-Booster/0.1",
        "Range": "bytes=0-0"
    })
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.status == 206 and bool(response.headers.get("Content-Range"))


def download_range(url, start, end, part_path, etag, last_modified):
    request = urllib.request.Request(url, headers={
        "User-Agent": "Download-Booster/0.1",
        "Range": f"bytes={start}-{end}"
    })
    if etag:
        request.add_header("If-Match", etag)
    elif last_modified:
        request.add_header("If-Unmodified-Since", last_modified)

    with urllib.request.urlopen(request, timeout=60) as response:
        if response.status != 206:
            raise RuntimeError("server stopped supporting range downloads")
        with open(part_path, "wb") as output:
            shutil.copyfileobj(response, output)


def normal_download(url, destination):
    request = urllib.request.Request(url, headers={"User-Agent": "Download-Booster/0.1"})
    with urllib.request.urlopen(request, timeout=60) as response:
        with open(destination, "wb") as output:
            shutil.copyfileobj(response, output)


def choose_destination(save_directory, url, headers):
    filename = safe_filename(url, headers)
    if save_directory:
        directory = os.path.abspath(os.path.expandvars(os.path.expanduser(save_directory)))
    else:
        directory = os.path.join(os.path.expanduser("~"), "Downloads")
    os.makedirs(directory, exist_ok=True)
    destination = os.path.join(directory, filename)

    root, extension = os.path.splitext(destination)
    counter = 1
    while os.path.exists(destination):
        destination = f"{root} ({counter}){extension}"
        counter += 1
    return destination


def parallel_download(url, save_directory, connections):
    status, headers, accept_ranges, length, etag, last_modified = probe(url)
    supports_range = accept_ranges == "bytes" or test_range_support(url)
    destination = choose_destination(save_directory, url, headers)

    if not supports_range or length is None or length < 1024 * 1024:
        normal_download(url, destination)
        return {
            "ok": True,
            "fallback": True,
            "mode": "normal",
            "message": "Range非対応または対象サイズが小さいため、通常ダウンロードを使用しました",
            "path": destination
        }

    connections = max(1, min(int(connections or 4), 16))
    part_size = max(1024 * 1024, (length + connections - 1) // connections)
    ranges = []
    start = 0
    while start < length:
        end = min(start + part_size - 1, length - 1)
        ranges.append((start, end))
        start = end + 1

    temp_directory = tempfile.mkdtemp(prefix="download_booster_")
    try:
        futures = []
        with ThreadPoolExecutor(max_workers=connections) as executor:
            for index, (start, end) in enumerate(ranges):
                part_path = os.path.join(temp_directory, f"part-{index}")
                future = executor.submit(download_range, url, start, end, part_path, etag, last_modified)
                futures.append((future, part_path))

            for future, _ in futures:
                future.result()

        with open(destination, "wb") as output:
            for _, part_path in futures:
                with open(part_path, "rb") as part:
                    shutil.copyfileobj(part, output)

        with open(destination, "rb") as downloaded:
            downloaded.seek(0, os.SEEK_END)
            if downloaded.tell() != length:
                raise RuntimeError("ダウンロードサイズが不一致です")

        return {
            "ok": True,
            "fallback": False,
            "mode": "parallel",
            "message": f"並列ダウンロード完了（{connections}接続）",
            "path": destination
        }
    except Exception:
        if os.path.exists(destination):
            os.remove(destination)
        normal_download(url, destination)
        return {
            "ok": True,
            "fallback": True,
            "mode": "normal",
            "message": "並列ダウンロードに失敗したため、通常ダウンロードへ切り替えました",
            "path": destination
        }
    finally:
        shutil.rmtree(temp_directory, ignore_errors=True)


def handle(message):
    action = message.get("action")
    if action != "download":
        return {"ok": False, "error": "unsupported action"}

    url = message.get("url", "")
    try:
        parallel = bool(message.get("parallel", True))
        save_directory = message.get("saveDirectory", "")
        if parallel:
            return parallel_download(url, save_directory, message.get("connections", 4))

        status, headers, _, _, _, _ = probe(url)
        destination = choose_destination(save_directory, url, headers)
        normal_download(url, destination)
        return {
            "ok": True,
            "fallback": False,
            "mode": "normal",
            "message": "通常ダウンロード完了",
            "path": destination
        }
    except Exception as error:
        return {"ok": False, "error": str(error)}


def main():
    message = read_message()
    if message is None:
        return
    send_message(handle(message))


if __name__ == "__main__":
    main()
