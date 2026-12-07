#!/usr/bin/env python3
import json
import logging
import os
import shutil
import struct
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOST_NAME = "download_booster"
MAX_SIZE = 16 * 1024 * 1024
WRITE_LOCK = threading.Lock()
CANCEL_LOCK = threading.Lock()
CANCELLATIONS = {}


class DownloadCancelled(Exception):
    pass


def setup_logging():
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Download-Booster" / "logs"
    else:
        base = Path.home() / ".cache" / "download-booster"
    try:
        base.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=base / "native-host.log", level=logging.INFO,
                            format="%(asctime)s %(levelname)s %(message)s")
    except OSError:
        logging.basicConfig(stream=sys.stderr, level=logging.INFO)


def read_exact(stream, length):
    chunks, remaining = [], length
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
    length = struct.unpack("<I", raw)[0]
    if length > MAX_SIZE:
        raise ValueError(f"Native Messaging payload too large: {length}")
    payload = read_exact(sys.stdin.buffer, length)
    if payload is None:
        raise ValueError("Native Messaging payload ended unexpectedly")
    return json.loads(payload.decode("utf-8"))


def send_message(message):
    payload = json.dumps(message, ensure_ascii=False).encode("utf-8")
    with WRITE_LOCK:
        sys.stdout.buffer.write(struct.pack("<I", len(payload)))
        sys.stdout.buffer.write(payload)
        sys.stdout.buffer.flush()


def report_progress(callback, received, total, status="downloading", message="ダウンロード中"):
    callback({"type": "progress", "status": status, "received": received,
              "total": total, "message": message})


def safe_filename(url, headers):
    disposition = headers.get("Content-Disposition", "")
    marker = "filename="
    if marker in disposition:
        name = disposition.split(marker, 1)[1].strip('"; ')
        if name:
            return os.path.basename(name)
    return os.path.basename(urllib.parse.urlparse(url).path) or "download"


def validate_url(url):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("only valid HTTP and HTTPS URLs are allowed")


def check_cancel(cancel_event):
    if cancel_event.is_set():
        raise DownloadCancelled("ダウンロードをキャンセルしました")


def probe(url, cancel_event):
    check_cancel(cancel_event)
    validate_url(url)
    request = urllib.request.Request(url, headers={"User-Agent": "Download-Booster/0.2"}, method="HEAD")
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            headers = response.headers
    except urllib.error.HTTPError as error:
        if error.code not in (405, 501):
            raise
        request = urllib.request.Request(url, headers={"User-Agent": "Download-Booster/0.2", "Range": "bytes=0-0"})
        with urllib.request.urlopen(request, timeout=15) as response:
            headers = response.headers
    content_length = headers.get("Content-Length")
    length = int(content_length) if content_length and content_length.isdigit() else None
    return headers, headers.get("Accept-Ranges", "").lower(), length, headers.get("ETag"), headers.get("Last-Modified")


def test_range_support(url, cancel_event):
    check_cancel(cancel_event)
    request = urllib.request.Request(url, headers={"User-Agent": "Download-Booster/0.2", "Range": "bytes=0-0"})
    with urllib.request.urlopen(request, timeout=15) as response:
        return response.status == 206 and bool(response.headers.get("Content-Range"))


def download_stream(url, destination, total, callback, cancel_event, message="通常ダウンロード中"):
    request = urllib.request.Request(url, headers={"User-Agent": "Download-Booster/0.2"})
    received = 0
    report_progress(callback, 0, total, message=message)
    with urllib.request.urlopen(request, timeout=10) as response, open(destination, "wb") as output:
        while True:
            check_cancel(cancel_event)
            chunk = response.read(128 * 1024)
            if not chunk:
                break
            output.write(chunk)
            received += len(chunk)
            report_progress(callback, received, total, message=message)
    check_cancel(cancel_event)
    return received


def download_range(url, start, end, part_path, etag, last_modified, on_chunk, cancel_event):
    request = urllib.request.Request(url, headers={"User-Agent": "Download-Booster/0.2", "Range": f"bytes={start}-{end}"})
    if etag:
        request.add_header("If-Match", etag)
    elif last_modified:
        request.add_header("If-Unmodified-Since", last_modified)
    received = 0
    with urllib.request.urlopen(request, timeout=10) as response:
        if response.status != 206:
            raise RuntimeError("server stopped supporting range downloads")
        with open(part_path, "wb") as output:
            while True:
                check_cancel(cancel_event)
                chunk = response.read(128 * 1024)
                if not chunk:
                    break
                output.write(chunk)
                received += len(chunk)
                on_chunk(len(chunk))
    if received != end - start + 1:
        raise RuntimeError("range size mismatch")


def choose_destination(save_directory, url, headers):
    filename = safe_filename(url, headers)
    directory = (os.path.abspath(os.path.expandvars(os.path.expanduser(save_directory)))
                 if save_directory else os.path.join(os.path.expanduser("~"), "Downloads"))
    os.makedirs(directory, exist_ok=True)
    destination = os.path.join(directory, filename)
    root, extension = os.path.splitext(destination)
    counter = 1
    while os.path.exists(destination):
        destination = f"{root} ({counter}){extension}"
        counter += 1
    return destination


def perform_download(message, callback, cancel_event):
    url, save_directory = message.get("url", ""), message.get("saveDirectory", "")
    parallel = bool(message.get("parallel", True))
    report_progress(callback, 0, None, "checking", "サーバーに接続してファイル情報を確認中")
    headers, accept_ranges, length, etag, last_modified = probe(url, cancel_event)
    destination = choose_destination(save_directory, url, headers)
    if not parallel:
        actual = download_stream(url, destination, length, callback, cancel_event)
        return {"ok": True, "mode": "normal", "message": "通常ダウンロード完了", "path": destination, "total": actual}
    supports_range = accept_ranges == "bytes" or test_range_support(url, cancel_event)
    if not supports_range or length is None or length < 1024 * 1024:
        actual = download_stream(url, destination, length, callback, cancel_event,
                                 "Range非対応または小さいファイルのため通常方式でダウンロード中")
        return {"ok": True, "fallback": True, "mode": "normal", "message": "Range非対応または対象サイズが小さいため通常方式で完了", "path": destination, "total": actual}
    connections = max(1, min(int(message.get("connections", 4) or 4), 16))
    part_size = max(1, (length + connections - 1) // connections)
    ranges, start = [], 0
    while start < length:
        end = min(start + part_size - 1, length - 1)
        ranges.append((start, end))
        start = end + 1
    temp_directory = tempfile.mkdtemp(prefix="download_booster_")
    try:
        report_progress(callback, 0, length, "downloading", f"並列ダウンロード中（{len(ranges)}接続）")
        lock = threading.Lock()
        received_total = 0
        def on_chunk(amount):
            nonlocal received_total
            with lock:
                received_total += amount
                current = received_total
            report_progress(callback, current, length, "downloading", f"並列ダウンロード中（{len(ranges)}接続）")
        parts = [os.path.join(temp_directory, f"part-{i}") for i in range(len(ranges))]
        with ThreadPoolExecutor(max_workers=connections) as executor:
            futures = [executor.submit(download_range, url, begin, end, parts[i], etag, last_modified, on_chunk, cancel_event)
                       for i, (begin, end) in enumerate(ranges)]
            for future in futures:
                future.result()
        check_cancel(cancel_event)
        with open(destination, "wb") as output:
            for part_path in parts:
                with open(part_path, "rb") as part:
                    shutil.copyfileobj(part, output)
        if os.path.getsize(destination) != length:
            raise RuntimeError("ダウンロードサイズが一致しません")
        return {"ok": True, "mode": "parallel", "message": f"並列ダウンロード完了（{len(ranges)}接続）", "path": destination, "total": length}
    except DownloadCancelled:
        if os.path.exists(destination):
            os.remove(destination)
        raise
    except Exception as error:
        logging.exception("Parallel transfer failed; attempting normal fallback")
        if cancel_event.is_set():
            raise DownloadCancelled("ダウンロードをキャンセルしました")
        if os.path.exists(destination):
            os.remove(destination)
        actual = download_stream(url, destination, length, callback, cancel_event, "並列転送失敗、通常方式へ切り替え中")
        return {"ok": True, "fallback": True, "mode": "normal", "message": f"並列転送失敗後、通常方式で完了: {error}", "path": destination, "total": actual}
    finally:
        shutil.rmtree(temp_directory, ignore_errors=True)


def run_download(message):
    download_id = message.get("downloadId")
    logging.info("Starting download request id=%s mode=%s url=%s", download_id,
                 "parallel" if message.get("parallel", True) else "normal", message.get("url", ""))
    with CANCEL_LOCK:
        cancel_event = threading.Event()
        CANCELLATIONS[download_id] = cancel_event
    def callback(progress):
        progress["downloadId"] = download_id
        send_message(progress)
    try:
        result = perform_download(message, callback, cancel_event)
    except DownloadCancelled:
        result = {"ok": False, "cancelled": True, "message": "ダウンロードをキャンセルしました"}
    except Exception as error:
        logging.exception("Download request failed")
        result = {"ok": False, "error": str(error)}
    finally:
        with CANCEL_LOCK:
            CANCELLATIONS.pop(download_id, None)
    logging.info("Finished download request id=%s result=%s", download_id, result.get("message", result.get("error", "ok")))
    send_message({"type": "result", "downloadId": download_id, "result": result})


def main():
    setup_logging()
    logging.info("Native host started (python=%s)", sys.executable)
    send_message({"type": "ready"})
    workers = []
    while True:
        try:
            message = read_message()
            if message is None:
                break
            action = message.get("action")
            logging.info("Received native message action=%s id=%s", action, message.get("downloadId"))
            if action == "cancel":
                with CANCEL_LOCK:
                    event = CANCELLATIONS.get(message.get("downloadId"))
                if event:
                    event.set()
                continue
            if action != "download":
                send_message({"type": "result", "downloadId": message.get("downloadId"),
                              "result": {"ok": False, "error": "unsupported action"}})
                continue
            worker = threading.Thread(target=run_download, args=(message,), daemon=True)
            workers.append(worker)
            worker.start()
        except Exception as error:
            logging.exception("Native host protocol failure")
            send_message({"type": "result", "result": {"ok": False, "error": str(error)}})
    for worker in workers:
        worker.join(timeout=12)
    logging.info("Native messaging input closed")


if __name__ == "__main__":
    main()
