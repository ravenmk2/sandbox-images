"""Offline build checks. Avoid running Chromium and model inference under QEMU."""

import io
import os
import sys
import wave
from pathlib import Path

import bs4
import cryptography
import cv2
import lxml.etree
import matplotlib
import numpy as np
import openpyxl
import pandas
import PIL.Image
import pymysql
import pytesseract
import redis
import requests
import yaml
import zxingcpp
from faster_whisper import WhisperModel
from faster_whisper.vad import get_speech_timestamps
from playwright.sync_api import sync_playwright


def check_browser():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.set_content("<h1>离线截图</h1>")
        assert page.screenshot().startswith(b"\x89PNG")
        browser.close()


def check_model():
    model = WhisperModel(
        os.environ["WHISPER_MODEL_DIR"], device="cpu", compute_type="int8",
        cpu_threads=2, local_files_only=True,
    )
    assert "zh" in model.supported_languages
    # transcribe uses the bundled ONNX voice activity detector.
    assert not get_speech_timestamps(np.zeros(16000, dtype=np.float32))
    # Use encoded audio to exercise PyAV as well as CTranslate2.
    audio = io.BytesIO()
    with wave.open(audio, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        wav.writeframes(np.zeros(16000, dtype=np.int16).tobytes())
    audio.seek(0)
    segments, _ = model.transcribe(audio, language="zh", beam_size=1)
    list(segments)


if __name__ == "__main__":
    assert sys.version_info[:2] == (3, 14)
    assert (Path(os.environ["WHISPER_MODEL_DIR"]) / "model.bin").is_file()
    if os.environ.get("BUILDARCH") == os.environ.get("TARGETARCH"):
        check_browser()
        check_model()
