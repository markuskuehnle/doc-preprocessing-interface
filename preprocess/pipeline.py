"""
OpenCV document preprocessing pipeline.

Sequential execution of crop, deskew, resize, grayscale, background normalization,
CLAHE, blur, sharpen, binarization, and morphological ops. Output is base64 for UI.
"""
import base64
from typing import Any, Dict

import cv2
import numpy as np


def _to_grayscale(image: np.ndarray, strategy: str) -> np.ndarray:
    """Converts to grayscale using the chosen channel or standard BGR2GRAY."""
    if len(image.shape) == 2:
        return image
    strategy = (strategy or "standard").lower()
    if strategy == "red":
        return image[:, :, 2].copy()
    if strategy == "green":
        return image[:, :, 1].copy()
    if strategy == "blue":
        return image[:, :, 0].copy()
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


def _normalize_background(gray: np.ndarray, blur_size: int) -> np.ndarray:
    """Flattens uneven illumination by subtracting a blurred background estimate."""
    if blur_size < 3 or blur_size % 2 == 0:
        blur_size = 3
    background: np.ndarray = cv2.GaussianBlur(gray, (blur_size, blur_size), 0)
    normalized: np.ndarray = np.clip(
        gray.astype(np.float32) - background.astype(np.float32) + 128, 0, 255
    ).astype(np.uint8)
    return normalized


def _unsharp_mask(image: np.ndarray, sigma: float, strength: float) -> np.ndarray:
    """Applies unsharp masking to sharpen edges."""
    blurred: np.ndarray = cv2.GaussianBlur(image, (0, 0), sigma)
    sharpened: np.ndarray = cv2.addWeighted(image, 1.0 + strength, blurred, -strength, 0)
    return np.clip(sharpened, 0, 255).astype(np.uint8)


def deskew_image(image: np.ndarray, max_angle_degrees: float = 10.0) -> np.ndarray:
    """
    Corrects document rotation by detecting dominant line angles and applying affine rotation.
    Clamps the correction to max_angle_degrees to avoid over-rotation.
    """
    gray: np.ndarray = (
        image
        if len(image.shape) == 2
        else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    )
    edges: np.ndarray = cv2.Canny(gray, 50, 150)
    lines = cv2.HoughLinesP(
        edges, 1, np.pi / 180, threshold=100, minLineLength=100, maxLineGap=10
    )

    if lines is None:
        return image

    angles: np.ndarray = np.array(
        [
            np.degrees(np.arctan2(y2 - y1, x2 - x1))
            for line in lines
            for x1, y1, x2, y2 in [line[0]]
        ]
    )
    angles = angles[np.abs(angles) < 45]
    if angles.size == 0:
        return image

    median_angle: float = float(np.median(angles))
    median_angle = max(-max_angle_degrees, min(max_angle_degrees, median_angle))
    if abs(median_angle) < 0.5:
        return image

    height, width = image.shape[:2]
    center = (width // 2, height // 2)
    rotation_matrix: np.ndarray = cv2.getRotationMatrix2D(center, median_angle, 1.0)
    rotated: np.ndarray = cv2.warpAffine(
        image,
        rotation_matrix,
        (width, height),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return rotated


def process_document_pipeline(original_image: np.ndarray, config: Dict[str, Any]) -> str:
    """
    Orchestrates the sequential execution of OpenCV algorithms on the uploaded document.

    Applies geometric transformations, filtering, and thresholding based on the active
    configuration state, encoding the final matrix into a base64 format for direct UI rendering.
    """
    processed_image: np.ndarray = original_image.copy()

    should_crop_borders: bool = config.get("shouldCropBorders", False)
    if should_crop_borders:
        crop_pixels: int = int(config.get("cropPixels", 10))
        crop_pixels = max(0, min(200, crop_pixels))
        h, w = processed_image.shape[:2]
        if crop_pixels * 2 < h and crop_pixels * 2 < w:
            processed_image = processed_image[crop_pixels : h - crop_pixels, crop_pixels : w - crop_pixels]

    should_apply_deskew: bool = config.get("shouldApplyDeskew", False)
    if should_apply_deskew:
        deskew_max_angle: float = float(config.get("deskewMaxAngle", 10.0))
        deskew_max_angle = max(1.0, min(15.0, deskew_max_angle))
        processed_image = deskew_image(processed_image, deskew_max_angle)

    should_resize: bool = config.get("shouldResize", False)
    if should_resize:
        resize_scale: float = float(config.get("resizeScale", 1.0))
        resize_scale = max(0.25, min(2.0, resize_scale))
        new_w: int = int(round(processed_image.shape[1] * resize_scale))
        new_h: int = int(round(processed_image.shape[0] * resize_scale))
        if new_w > 0 and new_h > 0:
            processed_image = cv2.resize(processed_image, (new_w, new_h), interpolation=cv2.INTER_AREA)

    should_convert_to_grayscale: bool = config.get("shouldConvertToGrayscale", False)
    if not should_convert_to_grayscale:
        _, buffer = cv2.imencode(".jpg", processed_image)
        encoded_string: str = base64.b64encode(buffer).decode("utf-8")
        return f"data:image/jpeg;base64,{encoded_string}"

    grayscale_strategy: str = str(config.get("grayscaleStrategy", "standard")).lower()
    processed_image = _to_grayscale(processed_image, grayscale_strategy)

    should_normalize_background: bool = config.get("shouldNormalizeBackground", False)
    if should_normalize_background:
        background_blur_size: int = int(config.get("backgroundBlurSize", 51))
        background_blur_size = max(3, min(99, background_blur_size))
        if background_blur_size % 2 == 0:
            background_blur_size += 1
        processed_image = _normalize_background(processed_image, background_blur_size)

    should_apply_clahe: bool = config.get("shouldApplyClahe", False)
    if should_apply_clahe:
        clahe_clip_limit: float = float(config.get("claheClipLimit", 2.0))
        clahe_clip_limit = max(1.0, min(10.0, clahe_clip_limit))
        clahe_tile_size: int = int(config.get("claheTileSize", 8))
        clahe_tile_size = max(4, min(32, clahe_tile_size))
        clahe = cv2.createCLAHE(clipLimit=clahe_clip_limit, tileGridSize=(clahe_tile_size, clahe_tile_size))
        processed_image = clahe.apply(processed_image)

    has_median_blur: bool = config.get("hasMedianBlur", False)
    if has_median_blur:
        kernel_size: int = config.get("blurKernelSize", 3)
        kernel_size = kernel_size if kernel_size % 2 == 1 else kernel_size + 1
        kernel_size = max(3, min(31, kernel_size))
        processed_image = cv2.medianBlur(processed_image, kernel_size)

    has_gaussian_blur: bool = config.get("hasGaussianBlur", False)
    if has_gaussian_blur:
        gaussian_size: int = int(config.get("gaussianKernelSize", 3))
        gaussian_size = gaussian_size if gaussian_size % 2 == 1 else gaussian_size + 1
        gaussian_size = max(3, min(31, gaussian_size))
        gaussian_sigma: float = float(config.get("gaussianSigma", 0))
        processed_image = cv2.GaussianBlur(processed_image, (gaussian_size, gaussian_size), gaussian_sigma)

    should_sharpen: bool = config.get("shouldSharpen", False)
    if should_sharpen:
        sharpen_strength: float = float(config.get("sharpenStrength", 1.0))
        sharpen_strength = max(0.1, min(3.0, sharpen_strength))
        processed_image = _unsharp_mask(processed_image, sigma=1.0, strength=sharpen_strength)

    is_binarization_active: bool = config.get("isBinarizationActive", False)
    if is_binarization_active:
        binarization_method: str = str(config.get("binarizationMethod", "otsu")).lower()
        if binarization_method == "fixed":
            thresh_value: int = int(config.get("binarizationThreshold", 127))
            thresh_value = max(0, min(255, thresh_value))
            _, processed_image = cv2.threshold(processed_image, thresh_value, 255, cv2.THRESH_BINARY)
        elif binarization_method == "adaptive":
            adaptive_block: int = int(config.get("adaptiveBlockSize", 11))
            adaptive_block = max(3, min(31, adaptive_block))
            if adaptive_block % 2 == 0:
                adaptive_block += 1
            adaptive_c: int = int(config.get("adaptiveC", 2))
            processed_image = cv2.adaptiveThreshold(
                processed_image, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, adaptive_block, adaptive_c
            )
        else:
            _, processed_image = cv2.threshold(
                processed_image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
            )

    morphological_op: str = str(config.get("morphologicalOp", "none")).lower()
    if morphological_op and morphological_op != "none" and is_binarization_active:
        morph_size: int = int(config.get("morphologicalKernelSize", 2))
        morph_size = max(1, min(15, morph_size))
        kernel: np.ndarray = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (morph_size * 2 + 1, morph_size * 2 + 1))
        if morphological_op == "opening":
            processed_image = cv2.morphologyEx(processed_image, cv2.MORPH_OPEN, kernel)
        elif morphological_op == "closing":
            processed_image = cv2.morphologyEx(processed_image, cv2.MORPH_CLOSE, kernel)
        elif morphological_op == "both":
            processed_image = cv2.morphologyEx(processed_image, cv2.MORPH_OPEN, kernel)
            processed_image = cv2.morphologyEx(processed_image, cv2.MORPH_CLOSE, kernel)

    _, buffer = cv2.imencode(".jpg", processed_image)
    encoded_string: str = base64.b64encode(buffer).decode("utf-8")
    return f"data:image/jpeg;base64,{encoded_string}"
