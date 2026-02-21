"""
Views for document upload and real-time preprocessing.

Upload stores the source image in the session cache; process applies the
pipeline and returns a base64 data URI for the frontend img src.
"""
import json
from pathlib import Path
from typing import Any, Dict

import cv2
import numpy as np
from django.http import JsonResponse, HttpRequest, HttpResponse
from django.views.decorators.http import require_http_methods

from preprocess.image_cache import get_cached_image, set_cached_image
from preprocess.pipeline import process_document_pipeline

_PIPELINE_SOURCE_PATH: Path = Path(__file__).resolve().parent / "pipeline.py"


def _pdf_first_page_to_ndarray(pdf_bytes: bytes) -> np.ndarray:
    """Renders the first page of a PDF to a BGR ndarray for OpenCV."""
    from pdf2image import convert_from_bytes

    pages = convert_from_bytes(pdf_bytes, first_page=1, last_page=1)
    if not pages:
        raise ValueError("PDF has no pages")
    pil_image = pages[0]
    rgb_array: np.ndarray = np.array(pil_image)
    bgr_array: np.ndarray = cv2.cvtColor(rgb_array, cv2.COLOR_RGB2BGR)
    return bgr_array


def _decode_upload_to_ndarray(file_bytes: bytes, content_type: str) -> np.ndarray:
    """Decodes uploaded file (image or PDF) into a BGR ndarray."""
    if content_type == "application/pdf":
        return _pdf_first_page_to_ndarray(file_bytes)

    ndarray: np.ndarray = np.frombuffer(file_bytes, dtype=np.uint8)
    image: np.ndarray = cv2.imdecode(ndarray, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Unsupported image format or corrupt file")
    return image


@require_http_methods(["GET"])
def index(request: HttpRequest) -> HttpResponse:
    """Serves the document preprocessing interface page."""
    from django.shortcuts import render

    return render(request, "preprocess/index.html")


@require_http_methods(["GET"])
def pipeline_source(request: HttpRequest) -> HttpResponse:
    """Returns the full pipeline.py source for the code sidebar (runnable script)."""
    content: str = _PIPELINE_SOURCE_PATH.read_text(encoding="utf-8")
    return HttpResponse(content, content_type="text/plain; charset=utf-8")


@require_http_methods(["POST"])
def upload(request: HttpRequest) -> JsonResponse:
    """Stores the uploaded image or PDF (first page) in the session cache."""
    if not request.FILES or "document" not in request.FILES:
        return JsonResponse({"ok": False, "error": "No file provided"}, status=400)

    uploaded_file = request.FILES["document"]
    content_type: str = uploaded_file.content_type or ""
    file_bytes: bytes = uploaded_file.read()

    try:
        image: np.ndarray = _decode_upload_to_ndarray(file_bytes, content_type)
    except ValueError as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)

    session_key: str = request.session.session_key
    if not session_key:
        request.session.create()
        session_key = request.session.session_key
    set_cached_image(session_key, image)
    return JsonResponse({"ok": True})


@require_http_methods(["POST"])
def process(request: HttpRequest) -> JsonResponse:
    """Applies the pipeline to the cached image and returns a base64 data URI."""
    session_key: str = request.session.session_key
    original_image: np.ndarray | None = get_cached_image(session_key)
    if original_image is None:
        return JsonResponse(
            {"ok": False, "error": "No document uploaded. Upload an image or PDF first."},
            status=400,
        )

    try:
        body: Dict[str, Any] = json.loads(request.body) if request.body else {}
    except json.JSONDecodeError:
        body = {}

    if not isinstance(body, dict):
        body = {}

    config: Dict[str, Any] = {
        "shouldCropBorders": bool(body.get("shouldCropBorders", False)),
        "cropPixels": int(body.get("cropPixels", 10)),
        "shouldApplyDeskew": bool(body.get("shouldApplyDeskew", False)),
        "deskewMaxAngle": float(body.get("deskewMaxAngle", 10.0)),
        "shouldResize": bool(body.get("shouldResize", False)),
        "resizeScale": float(body.get("resizeScale", 1.0)),
        "shouldConvertToGrayscale": bool(body.get("shouldConvertToGrayscale", False)),
        "grayscaleStrategy": str(body.get("grayscaleStrategy", "standard")),
        "shouldNormalizeBackground": bool(body.get("shouldNormalizeBackground", False)),
        "backgroundBlurSize": int(body.get("backgroundBlurSize", 51)),
        "shouldApplyClahe": bool(body.get("shouldApplyClahe", False)),
        "claheClipLimit": float(body.get("claheClipLimit", 2.0)),
        "claheTileSize": int(body.get("claheTileSize", 8)),
        "hasMedianBlur": bool(body.get("hasMedianBlur", False)),
        "blurKernelSize": int(body.get("blurKernelSize", 3)),
        "hasGaussianBlur": bool(body.get("hasGaussianBlur", False)),
        "gaussianKernelSize": int(body.get("gaussianKernelSize", 3)),
        "gaussianSigma": float(body.get("gaussianSigma", 0)),
        "shouldSharpen": bool(body.get("shouldSharpen", False)),
        "sharpenStrength": float(body.get("sharpenStrength", 1.0)),
        "isBinarizationActive": bool(body.get("isBinarizationActive", False)),
        "binarizationMethod": str(body.get("binarizationMethod", "otsu")),
        "binarizationThreshold": int(body.get("binarizationThreshold", 127)),
        "adaptiveBlockSize": int(body.get("adaptiveBlockSize", 11)),
        "adaptiveC": int(body.get("adaptiveC", 2)),
        "morphologicalOp": str(body.get("morphologicalOp", "none")),
        "morphologicalKernelSize": int(body.get("morphologicalKernelSize", 2)),
    }
    config["cropPixels"] = max(0, min(200, config["cropPixels"]))
    config["deskewMaxAngle"] = max(1.0, min(15.0, config["deskewMaxAngle"]))
    config["resizeScale"] = max(0.25, min(2.0, config["resizeScale"]))
    config["backgroundBlurSize"] = max(3, min(99, config["backgroundBlurSize"]))
    config["claheClipLimit"] = max(1.0, min(10.0, config["claheClipLimit"]))
    config["claheTileSize"] = max(4, min(32, config["claheTileSize"]))
    kernel = config["blurKernelSize"]
    config["blurKernelSize"] = max(1, min(31, kernel if kernel % 2 == 1 else kernel + 1))
    gk = config["gaussianKernelSize"]
    config["gaussianKernelSize"] = max(3, min(31, gk if gk % 2 == 1 else gk + 1))
    config["sharpenStrength"] = max(0.1, min(3.0, config["sharpenStrength"]))
    config["binarizationThreshold"] = max(0, min(255, config["binarizationThreshold"]))
    ab = config["adaptiveBlockSize"]
    config["adaptiveBlockSize"] = max(3, min(31, ab if ab % 2 == 1 else ab + 1))
    config["morphologicalKernelSize"] = max(1, min(15, config["morphologicalKernelSize"]))

    data_uri: str = process_document_pipeline(original_image, config)
    return JsonResponse({"ok": True, "dataUri": data_uri})
