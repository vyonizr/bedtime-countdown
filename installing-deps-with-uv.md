# Installing Python Dependencies Efficiently with `uv`

This guide explains how to use `uv` to install packages from a `requirements.txt` file without bloating your system.

---

## 🚀 Quick Start (Standard Installation)

To install packages from an existing `requirements.txt` file using `uv`, run this command in your terminal:

```bash
uv pip install -r requirements.txt
```

---

## 🛠️ Step-by-Step Clean Workflow

To get the full, non-bloated benefits of `uv` (using its global cache and hard-linking system), follow this standard workflow:

### 1. Create a Virtual Environment
```bash
uv venv
```

### 2. Activate the Environment
* **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```
* **Windows:**
  ```bash
  .venv\Scripts\activate
  ```

### 3. Install the Requirements
```bash
uv pip install -r requirements.txt
```

---

## 💡 Advanced Pro-Tips

### Prevents Bloat: Synchronize Your Environment
Standard installation only *adds* packages. If you want your environment to **exactly** match your file—automatically deleting any unlisted, bloated packages—use `sync`:
```bash
uv pip sync requirements.txt
```

### Shortcut: Install Without Activation
You can install packages directly into your local virtual environment without activating it by pointing `uv` directly to the Python binary:
```bash
uv pip install -r requirements.txt --python .venv
```

### Optimize for Docker (Production Deployment)
If you are copying this workflow into a Dockerfile, disable caching to keep your image size as small as possible:
```bash
uv pip install --no-cache -r requirements.txt
```
