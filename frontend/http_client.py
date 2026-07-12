from __future__ import annotations

import json
import mimetypes
from pathlib import Path
from urllib.parse import urlparse
import uuid
from urllib import error as urllib_error
from urllib import request as urllib_request


try:
    import requests as _requests
except ImportError:
    _requests = None


class RequestException(Exception):
    pass


class ResponseWrapper:
    def __init__(self, status_code: int, payload: bytes, headers: dict[str, str] | None = None) -> None:
        self.status_code = int(status_code)
        self._payload = payload
        self.headers = headers or {}

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300

    @property
    def text(self) -> str:
        return self._payload.decode("utf-8", errors="replace")

    def json(self) -> dict:
        return json.loads(self.text)

    def raise_for_status(self) -> None:
        if not self.ok:
            raise RequestException(f"HTTP {self.status_code}: {self.text}")


def _is_loopback_url(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").strip().lower()
    except Exception:
        return False
    return host in {"127.0.0.1", "localhost", "::1"}


def _multipart_body(field_name: str, filename: str, payload: bytes, content_type: str) -> tuple[bytes, str]:
    boundary = f"hsie-{uuid.uuid4().hex}"
    lines = [
        f"--{boundary}\r\n".encode("utf-8"),
        f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode("utf-8"),
        f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"),
        payload,
        b"\r\n",
        f"--{boundary}--\r\n".encode("utf-8"),
    ]
    return b"".join(lines), boundary


def _stdlib_request(method: str, url: str, *, json_body: dict | None = None, files: dict | None = None, headers: dict[str, str] | None = None, timeout: float = 30.0) -> ResponseWrapper:
    request_headers = dict(headers or {})
    data: bytes | None = None

    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        request_headers.setdefault("Content-Type", "application/json")
    elif files is not None:
        name, file_tuple = next(iter(files.items()))
        filename, payload, content_type = file_tuple
        resolved_type = content_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"
        data, boundary = _multipart_body(name, filename, payload, resolved_type)
        request_headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"

    req = urllib_request.Request(url=url, data=data, headers=request_headers, method=method.upper())
    try:
        with urllib_request.urlopen(req, timeout=timeout) as response:
            payload = response.read()
            return ResponseWrapper(response.status, payload, dict(response.headers.items()))
    except urllib_error.HTTPError as exc:
        return ResponseWrapper(exc.code, exc.read(), dict(exc.headers.items()))
    except urllib_error.URLError as exc:
        raise RequestException(str(exc.reason)) from exc


def get(url: str, *, headers: dict[str, str] | None = None, timeout: float = 30.0) -> ResponseWrapper:
    if _requests is not None:
        try:
            request_kwargs: dict = {"headers": headers, "timeout": timeout}
            if _is_loopback_url(url):
                # Corporate proxies can return 403 for localhost unless explicitly bypassed.
                request_kwargs["proxies"] = {"http": "", "https": ""}
            response = _requests.get(url, **request_kwargs)
            return ResponseWrapper(response.status_code, response.content, dict(response.headers))
        except Exception as exc:  # noqa: BLE001
            raise RequestException(str(exc)) from exc
    return _stdlib_request("GET", url, headers=headers, timeout=timeout)


def post(url: str, *, json_body: dict | None = None, files: dict | None = None, headers: dict[str, str] | None = None, timeout: float = 30.0) -> ResponseWrapper:
    if _requests is not None:
        try:
            request_kwargs: dict = {"json": json_body, "files": files, "headers": headers, "timeout": timeout}
            if _is_loopback_url(url):
                # Keep local backend traffic off proxy infrastructure.
                request_kwargs["proxies"] = {"http": "", "https": ""}
            response = _requests.post(url, **request_kwargs)
            return ResponseWrapper(response.status_code, response.content, dict(response.headers))
        except Exception as exc:  # noqa: BLE001
            raise RequestException(str(exc)) from exc
    return _stdlib_request("POST", url, json_body=json_body, files=files, headers=headers, timeout=timeout)