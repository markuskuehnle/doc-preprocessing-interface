(function () {
  "use strict";

  const previewEl = document.getElementById("preview");
  const uploadStatusEl = document.getElementById("upload-status");
  const processStatusEl = document.getElementById("process-status");
  const documentInput = document.getElementById("document");
  const binarizationThresholdWrap = document.getElementById("binarizationThresholdWrap");
  const adaptiveParamsWrap = document.getElementById("adaptiveParamsWrap");
  const adaptiveCWrap = document.getElementById("adaptiveCWrap");

  function getCsrfToken() {
    const name = "csrftoken";
    const cookies = document.cookie.split(";");
    for (let i = 0; i < cookies.length; i++) {
      const parts = cookies[i].trim().split("=");
      if (parts[0] === name) return parts[1];
    }
    return "";
  }

  function getConfig() {
    var blurKernelEl = document.getElementById("blurKernelSize");
    var kernel = blurKernelEl ? parseInt(blurKernelEl.value, 10) : 3;
    if (kernel % 2 === 0) kernel += 1;
    return {
      shouldCropBorders: document.getElementById("shouldCropBorders").checked,
      cropPixels: parseInt(document.getElementById("cropPixels").value, 10),
      shouldApplyDeskew: document.getElementById("shouldApplyDeskew").checked,
      deskewMaxAngle: parseFloat(document.getElementById("deskewMaxAngle").value, 10),
      shouldResize: document.getElementById("shouldResize").checked,
      resizeScale: parseFloat(document.getElementById("resizeScale").value, 10),
      shouldConvertToGrayscale: document.getElementById("shouldConvertToGrayscale").checked,
      grayscaleStrategy: document.getElementById("grayscaleStrategy").value,
      shouldNormalizeBackground: document.getElementById("shouldNormalizeBackground").checked,
      backgroundBlurSize: parseInt(document.getElementById("backgroundBlurSize").value, 10),
      shouldApplyClahe: document.getElementById("shouldApplyClahe").checked,
      claheClipLimit: parseFloat(document.getElementById("claheClipLimit").value, 10),
      claheTileSize: parseInt(document.getElementById("claheTileSize").value, 10),
      hasMedianBlur: document.getElementById("hasMedianBlur").checked,
      blurKernelSize: kernel,
      hasGaussianBlur: document.getElementById("hasGaussianBlur").checked,
      gaussianKernelSize: parseInt(document.getElementById("gaussianKernelSize").value, 10),
      gaussianSigma: parseFloat(document.getElementById("gaussianSigma").value, 10),
      shouldSharpen: document.getElementById("shouldSharpen").checked,
      sharpenStrength: parseFloat(document.getElementById("sharpenStrength").value, 10),
      isBinarizationActive: document.getElementById("isBinarizationActive").checked,
      binarizationMethod: document.getElementById("binarizationMethod").value,
      binarizationThreshold: parseInt(document.getElementById("binarizationThreshold").value, 10),
      adaptiveBlockSize: parseInt(document.getElementById("adaptiveBlockSize").value, 10),
      adaptiveC: parseInt(document.getElementById("adaptiveC").value, 10),
      morphologicalOp: document.getElementById("morphologicalOp").value,
      morphologicalKernelSize: parseInt(document.getElementById("morphologicalKernelSize").value, 10),
    };
  }

  function setUploadStatus(message, isError) {
    uploadStatusEl.textContent = message;
    uploadStatusEl.className = "status" + (isError ? " error" : "");
  }

  function setProcessStatus(message, isError, isLoading) {
    processStatusEl.textContent = message;
    processStatusEl.className = "status" + (isError ? " error" : isLoading ? " loading" : "");
  }

  function fetchProcessedImage() {
    var config = getConfig();
    setProcessStatus("Updating…", false, true);
    fetch("/process/", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": getCsrfToken(),
      },
      body: JSON.stringify(config),
    })
      .then(function (response) {
        return response.json().then(function (data) {
          return { ok: response.ok, data: data };
        });
      })
      .then(function (result) {
        setProcessStatus("", false, false);
        if (result.ok && result.data.ok && result.data.dataUri) {
          previewEl.src = result.data.dataUri;
        } else {
          setProcessStatus(result.data.error || "Processing failed", true);
        }
      })
      .catch(function () {
        setProcessStatus("Network error", true);
      });
  }

  function uploadDocument(file) {
    if (!file) return;
    setUploadStatus("Uploading…", false);
    var formData = new FormData();
    formData.append("document", file);
    formData.append("csrfmiddlewaretoken", getCsrfToken());

    fetch("/upload/", {
      method: "POST",
      body: formData,
    })
      .then(function (response) {
        return response.json();
      })
      .then(function (data) {
        if (data.ok) {
          setUploadStatus("Uploaded. Adjust settings to preview.");
          fetchProcessedImage();
        } else {
          setUploadStatus(data.error || "Upload failed", true);
        }
      })
      .catch(function () {
        setUploadStatus("Upload failed", true);
      });
  }

  function bindRangeDisplay(inputId, valueId) {
    var input = document.getElementById(inputId);
    var valueEl = document.getElementById(valueId);
    if (!input || !valueEl) return;
    valueEl.textContent = input.value;
    input.addEventListener("input", function () {
      valueEl.textContent = input.value;
      fetchProcessedImage();
    });
  }

  function toggleBinarizationOptions() {
    var method = document.getElementById("binarizationMethod").value;
    binarizationThresholdWrap.style.display = method === "fixed" ? "block" : "none";
    var showAdaptive = method === "adaptive";
    adaptiveParamsWrap.style.display = showAdaptive ? "block" : "none";
    adaptiveCWrap.style.display = showAdaptive ? "block" : "none";
  }

  function formatConfigValue(value) {
    if (typeof value === "boolean") return value ? "True" : "False";
    if (typeof value === "string") return "\"" + value.replace(/\\/g, "\\\\").replace(/"/g, "\\\"") + "\"";
    if (typeof value === "number") return String(value);
    return "None";
  }

  function generateConfigBlock() {
    var config = getConfig();
    var lines = [
      "# --- Config from UI (current selection) ---",
      "# original_image: np.ndarray (BGR, e.g. from cv2.imread)",
      "",
      "config = {",
    ];
    var keys = [
      "shouldCropBorders", "cropPixels", "shouldApplyDeskew", "deskewMaxAngle",
      "shouldResize", "resizeScale", "shouldConvertToGrayscale", "grayscaleStrategy",
      "shouldNormalizeBackground", "backgroundBlurSize", "shouldApplyClahe",
      "claheClipLimit", "claheTileSize", "hasMedianBlur", "blurKernelSize",
      "hasGaussianBlur", "gaussianKernelSize", "gaussianSigma", "shouldSharpen",
      "sharpenStrength", "isBinarizationActive", "binarizationMethod",
      "binarizationThreshold", "adaptiveBlockSize", "adaptiveC",
      "morphologicalOp", "morphologicalKernelSize",
    ];
    keys.forEach(function (key) {
      var value = config[key];
      if (value === undefined) return;
      lines.push("    \"" + key + "\": " + formatConfigValue(value) + ",");
    });
    lines.push("}");
    lines.push("");
    lines.push("result_data_uri = process_document_pipeline(original_image, config)");
    lines.push("# result_data_uri is \"data:image/jpeg;base64,...\"");
    return lines.join("\n");
  }

  var cachedPipelineSource = null;

  function openCodeSidebar() {
    var codeEl = document.getElementById("pipeline-code");
    var sidebar = document.getElementById("code-sidebar");
    sidebar.classList.add("is-open");
    codeEl.textContent = "Loading pipeline source...";

    function showFullCode() {
      var configBlock = generateConfigBlock();
      var fullCode = (cachedPipelineSource || "") + "\n\n" + configBlock;
      codeEl.textContent = fullCode;
    }

    if (cachedPipelineSource !== null) {
      showFullCode();
      return;
    }
    fetch("/pipeline/source/")
      .then(function (response) {
        if (!response.ok) throw new Error("Failed to load pipeline source");
        return response.text();
      })
      .then(function (text) {
        cachedPipelineSource = text;
        showFullCode();
      })
      .catch(function () {
        codeEl.textContent = "# Failed to load pipeline source. Check the console.";
      });
  }

  function closeCodeSidebar() {
    document.getElementById("code-sidebar").classList.remove("is-open");
  }

  function copyPipelineCodeToClipboard() {
    var code = document.getElementById("pipeline-code").textContent;
    if (!code || code.indexOf("Loading") === 0) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(code).then(function () {
        var btn = document.getElementById("copy-pipeline-code");
        var orig = btn.textContent;
        btn.textContent = "Copied";
        setTimeout(function () { btn.textContent = orig; }, 1500);
      });
    }
  }

  document.getElementById("show-pipeline-code").addEventListener("click", openCodeSidebar);
  document.getElementById("close-code-sidebar").addEventListener("click", closeCodeSidebar);
  document.getElementById("copy-pipeline-code").addEventListener("click", copyPipelineCodeToClipboard);

  documentInput.addEventListener("change", function () {
    uploadDocument(documentInput.files[0]);
  });

  [
    "shouldCropBorders", "shouldApplyDeskew", "shouldResize",
    "shouldConvertToGrayscale", "shouldNormalizeBackground", "shouldApplyClahe",
    "hasMedianBlur", "hasGaussianBlur", "shouldSharpen", "isBinarizationActive"
  ].forEach(function (id) {
    var el = document.getElementById(id);
    if (el) el.addEventListener("change", fetchProcessedImage);
  });

  var rangeBindings = [
    ["cropPixels", "cropPixelsValue"],
    ["deskewMaxAngle", "deskewMaxAngleValue"],
    ["resizeScale", "resizeScaleValue"],
    ["backgroundBlurSize", "backgroundBlurSizeValue"],
    ["claheClipLimit", "claheClipLimitValue"],
    ["claheTileSize", "claheTileSizeValue"],
    ["blurKernelSize", "blurKernelSizeValue"],
    ["gaussianKernelSize", "gaussianKernelSizeValue"],
    ["gaussianSigma", "gaussianSigmaValue"],
    ["sharpenStrength", "sharpenStrengthValue"],
    ["binarizationThreshold", "binarizationThresholdValue"],
    ["adaptiveBlockSize", "adaptiveBlockSizeValue"],
    ["adaptiveC", "adaptiveCValue"],
    ["morphologicalKernelSize", "morphologicalKernelSizeValue"],
  ];
  rangeBindings.forEach(function (pair) {
    bindRangeDisplay(pair[0], pair[1]);
  });

  document.getElementById("grayscaleStrategy").addEventListener("change", fetchProcessedImage);
  document.getElementById("binarizationMethod").addEventListener("change", function () {
    toggleBinarizationOptions();
    fetchProcessedImage();
  });
  document.getElementById("morphologicalOp").addEventListener("change", fetchProcessedImage);

  toggleBinarizationOptions();
})();
