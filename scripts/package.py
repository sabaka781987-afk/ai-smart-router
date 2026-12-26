"""Reproducibly package the public plugin using Python's standard library."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist"

def main():
    manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    version = manifest["version"]
    if not version or any(c not in "0123456789." for c in version):
        raise ValueError("Invalid version")
    paths = [ROOT / "README.md", ROOT / "plugin.json"]
    for directory in ("assets", "skills"):
        for path in (ROOT / directory).rglob("*"):
            if path.is_symlink():
                raise ValueError(f"Symlink not supported: {path}")
            if path.is_file() and not any(p.startswith(".") or p == "__pycache__" for p in path.relative_to(ROOT).parts) and path.suffix not in (".pyc", ".pyo"):
                paths.append(path)
    files = {path.relative_to(ROOT).as_posix(): path.read_bytes() for path in paths}
    interface = manifest["extensions"]["com.openai"]["interface"]
    for key in ("logo", "composerIcon"):
        if interface[key].removeprefix("./") not in files:
            raise ValueError(f"Missing manifest asset: {key}")
    if "skills/smart-router/SKILL.md" not in files:
        raise ValueError("Missing skill")
    OUT.mkdir(exist_ok=True)
    target = OUT / f"AI-Smart-Router-{version}.zip"
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, content in sorted(files.items()):
            info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert sorted(archive.namelist()) == sorted(files)
        assert all(archive.read(name) == content for name, content in files.items())
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".zip.sha256").write_text(f"{digest}  {target.name}\n", encoding="utf-8")
    print(f"{target.name}: {len(files)} files, SHA256 {digest}")

if __name__ == "__main__":
    main()
