# Document Preprocessing Interface

![Screenshot](imgs/screen_1.png)

Real-time document preprocessing in the browser. Upload an image or PDF and tweak geometry, contrast, blur, and binarization in the sidebar. The preview updates live. You can export the full Python pipeline code for the current settings to paste into a script or Jupyter notebook.

**Features**

- Upload image or PDF (first page); preview updates without reload
- Optional grayscale; geometry: crop borders, deskew, resize
- Color & contrast: background normalization, CLAHE (clip limit, tile size)
- Blur & sharpen: median blur, Gaussian blur, unsharp mask
- Binarization: Otsu, fixed threshold, or adaptive (Gaussian); morphological cleanup (opening/closing)
- Right sidebar: “Show pipeline code” to view and copy the full Python pipeline + config

**Setup**

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1   # Windows
# source .venv/bin/activate   # Linux/macOS
pip install -r requirements.txt
```

For PDF uploads, install [Poppler](https://poppler.freedesktop.org/) and add its `bin` to PATH.

**Run**

```bash
python manage.py runserver
```

Open http://127.0.0.1:8000/

**Docker**

```bash
docker build -t doc-preprocess .
docker run -p 8000:8000 doc-preprocess
```

Open http://localhost:8000/
