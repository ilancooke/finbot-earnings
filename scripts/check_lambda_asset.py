"""Offline native Linux/Python 3.13 check, with only asset imports."""
import io
import platform
from pathlib import Path
import sys


def main():
    if sys.platform != "linux" or platform.machine() != "x86_64" or sys.version_info[:2] != (3, 13):
        raise ValueError("Native verification requires Linux x86_64 Python 3.13")
    asset = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(asset))
    # No credentials, sockets or service clients are needed.
    import socket
    def forbidden(*args, **kwargs):
        raise AssertionError("network forbidden during Lambda asset verification")
    socket.socket.connect = forbidden
    socket.create_connection = forbidden
    import boto3
    import html5lib
    import httpx
    import jsonschema
    import openai
    import pydantic_core
    import jiter
    import rpds
    from PIL import Image
    from finbot_earnings.processing import lambda_handler, fiscal_runtime
    from finbot_earnings.processing.fiscal.config import digest, load_config, local_schema
    from finbot_earnings.processing.fiscal.html_text import plain_text_preview
    for module in (boto3, html5lib, httpx, jsonschema, openai, pydantic_core, jiter, rpds, Image,
                   lambda_handler, fiscal_runtime):
        assert Path(module.__file__).resolve().is_relative_to(asset), module.__name__
    assert digest(load_config()) == sys.argv[2], "Packaged config differs from the deployment config"
    jsonschema.Draft202012Validator.check_schema(local_schema())
    for format in ("JPEG", "PNG", "GIF"):
        data = io.BytesIO()
        Image.new("RGB", (3, 2), "red").save(data, format=format)
        data.seek(0)
        with Image.open(data) as image:
            image.load()
            assert image.size == (3, 2) and image.format == format
    assert "1.23" in plain_text_preview(b"<html><body><table><tr><td>EPS</td><td>1.23</td></tr></table></body></html>")
    print("Lambda asset imports, frozen identities, HTML parser and JPEG/PNG/GIF decoders verified offline")


if __name__ == "__main__":
    main()
