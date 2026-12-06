#!/usr/bin/env python3
import json
import os
import shutil
import struct
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HOST_NAME = "download_booster"
MAX_SIZE = 16 * 1024 * 1024
WRITE_LOCK = threading.Lock()
PROGRESS_INTERVAL = 0.35


def read_exact(stream, length):
    chunks = []
    remaining = length
    while remaining:
        chunk = stream.read(remaining)
        if not chunk:
            return None
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def read_message():
    raw = read_exact(sys.stdin.buffer, 4)
    if raw is None:
        return None
    length = struct.unpack("=I", raw)[0]
    if length > MAX_SIZE:
        raise ValueError("message too large")
    payload = read_exact(sys.stdin.buffer, length)
    if payload is None:
        raise ValueError("invalid message length")
    return json.loads(payload.decode("utf-8"))


def send_message(message):
    payload = json.dumps(message, ensure_ascii=False).encode("utf-8")
    with WRITE_LOCK:
        sys.stdout.buffer.write(struct.pack("=I", len(payload)))
        sys.stdout.buffer.write(payload)
        sys.stdout.buffer.flush()


def report_progress(callback, received, total, status="downloading", message="ダウンロード中", force=False):
    if callback:
        callback({
            "type": "progress",
            "status": status,
            "received": received,
            "total": total,
            "message": message,
            "force": force,
        })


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


def download_stream(url, destination, total, callback, message="通常ダウンロード中"):
    request = urllib.request.Request(url, headers={"User-Agent": "Download-Booster/0.1"})
    received = 0
    report_progress(callback, received, total, "downloading", message, force=True)
    with urllib.request.urlopen(request, timeout=60) as response, open(destination, "wb") as output:
        while True:
            chunk = response.read(256 * 1024)
            if not chunk:
                break
            output.write(chunk)
            received += len(chunk)
            report_progress(callback, received, total, "downloading", message)
    report_progress(callback, received, total or received, "downloading", message, force=True)
    return received


def download_range(url, start, end, part_path, etag, last_modified, on_chunk):
    request = urllib.request.Request(url, headers={
        "User-Agent": "Download-Booster/0.1",
        "Range": f"bytes={start}-{end}"
    })
    if etag:
        request.add_header("If-Match", etag)
    elif last_modified:
        request.add_header("If-Unmodified-Since", last_modified)

    received = 0
    with urllib.request.urlopen(request, timeout=60) as response:
        if response.status != 206:
            raise RuntimeError("server stopped supporting range downloads")
        with open(part_path, "wb") as output:
            while True:
                chunk = response.read(256 * 1024)
                if not chunk:
                    break
                output.write(chunk)
                received += len(chunk)
                on_chunk(len(chunk))
    expected = end - start + 1
    if received != expected:
        raise RuntimeError(f"range size mismatch: expected {expected}, got {received}")


def normal_download(url, destination, total, callback, message="通常ダウンロード中"):
    return download_stream(url, destination, total, callback, message)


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


def parallel_download(url, save_directory, connections, callback):
    report_progress(callback, 0, None, "checking", "Range対応とファイル情報を確認中", force=True)
    _, headers, accept_ranges, length, etag, last_modified = probe(url)
    supports_range = accept_ranges == "bytes" or test_range_support(url)
    destination = choose_destination(save_directory, url, headers)

    if not supports_range or length is None or length < 1024 * 1024:
        reason = "Range非対応または対象サイズが小さいため、通���ダウンロード中"
        actual = normal_download(url, destination, length, callback, reason)
        return {
            "ok": True,
            "fallback": True,
            "mode": "normal",
            "message": "Range非対応または対象サイズが小さいため、通常ダウンロードしました",
            "path": destination,
            "total": actual,
        }

    connections = max(1, min(int(connections or 4), 16))
    part_size = max(1, (length + connections - 1) // connections)
    ranges = []
    start = 0
    while start < length:
        end = min(start + part_size - 1, length - 1)
        ranges.append((start, end))
        start = end + 1

    temp_directory = tempfile.mkdtemp(prefix="download_booster_")
    try:
        report_progress(callback, 0, length, "downloading", f"並列ダウンロード中（{len(ranges)}接続）", force=True)
        progress_lock = threading.Lock()
        completed_bytes = 0
        last_report = 0.0

        def on_chunk(amount):
            nonlocal completed_bytes, last_report
            with progress_lock:
                completed_bytes += amount
                now = time.monotonic()
                if now - last_report < PROGRESS_INTERVAL and completed_bytes < length:
                    return
                last_report = now
                current = completed_bytes
            report_progress(callback, current, length, "downloading", f"並列ダウンロード中（{len(ranges)}接続）")

        parts = [os.path.join(temp_directory, f"part-{index}") for index in range(len(ranges))]
        with ThreadPoolExecutor(max_workers=connections) as executor:
            futures = [
                executor.submit(download_range, url, start, end, parts[index], etag, last_modified, on_chunk)
                for index, (start, end) in enumerate(ranges)
            ]
            for future in futures:
                future.result()

        with open(destination, "wb") as output:
            for part_path in parts:
                with open(part_path, "rb") as part:
                    shutil.copyfileobj(part, output)
        if os.path.getsize(destination) != length:
            raise RuntimeError("ダウンロードサイズが不一致です")

        report_progress(callback, length, length, "downloading", "ファイルを結合しました", force=True)
        return {
            "ok": True,
            "fallback": False,
            "mode": "parallel",
            "message": f"並列ダウンロード完了（{len(ranges)}接続）",
            "path": destination,
            "total": length,
        }
    except Exception as error:
        if os.path.exists(destination):
            os.remove(destination)
        print(f"Parallel transfer failed; falling back to normal download: {error}", file=sys.stderr, flush=True)
        report_progress(callback, 0, None, "downloading", "並列ダウンロードに失敗したため、通常方式へ切り替え中", force=True)
        actual = normal_download(url, destination, length, callback, "通常方式へフォールバック中")
        return {
            "ok": True,
            "fallback": True,
            "mode": "normal",
            "message": "並列ダウンロードに失敗したため、通常ダウンロードへ切り替えました",
            "path": destination,
            "total": actual,
        }
    finally:
        shutil.rmtree(temp_directory, ignore_errors=True)


def handle(message, callback):
    if message.get("action") != "download":
        return {"ok": False, "error": "unsupported action"}
    try:
        save_directory = message.get("saveDirectory", "")
        if message.get("parallel", True):
            return parallel_download(message.get("url", ""), save_directory, message.get("connections", 4), callback)
        report_progress(callback, 0, None, "checking", "ファイル情報を確認中", force=True)
        _, headers, _, length, _, _ = probe(message.get("url", ""))
        destination = choose_destination(save_directory, message["url"], headers)
        actual = normal_download(message["url"], destination, length, callback)
        return {
            "ok": True,
            "fallback": False,
            "mode": "normal",
            "message": "通常ダウンロード完了",
            "path": destination,
            "total": actual,
        }
    except Exception as error:
        return {"ok": False, "error": str(error)}


def main():
    while True:
        try:
            message = read_message()
            if message is None:
                return
            download_id = message.get("downloadId")

            def callback(progress):
                progress.pop("force", None)
                progress["downloadId"] = download_id
                send_message(progress)

            result = handle(message, callback)
            send_message({"type": "result", "downloadId": download_id, "result": result})
        except Exception as error:
            print(f"Native host error: {error}\n{traceback.format_exc()}", file=sys.stderr, flush=True)
            try:
                send_message({"type": "result", "result": {"ok": False, "error": str(error)}})
            except (BrokenPipeError, OSError):
                return


if __name__ == "__main__":
    main()
