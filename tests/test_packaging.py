#!/usr/bin/env python3
"""Tests for the portable-build spec and the GitHub Pages publish scope.

Both are easy to break silently:
  * the PyInstaller spec decides which files end up inside the exe, and a
    missing entry means the shipped app 404s on a page it should serve;
  * the Pages workflow decides what becomes public on the internet, and
    widening it would publish tests/, scripts/ and serve.py by accident.
"""
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "taiko-personal.spec"
WORKFLOW = ROOT / ".github" / "workflows" / "pages.yml"

# Files the site needs at runtime; must match serve.py's ALLOWED_STATIC.
REQUIRED_STATIC = [
    "index.html",
    "personal.html",
    "personal-en.html",
    "styles.css",
    "app.js",
    "personal.js",
    "api-config.js",
    "data/recommend.json",
]

# Files that must never be published to the public Pages site.
NEVER_PUBLISH = [
    "serve.py",
    "build_portable.py",
    "config.example.json",
    "tests/test_serve.py",
    "scripts/build_dataset.py",
    "README.md",
    "README.zh.md",
    "DEPLOY.md",
    "DEPLOY.zh.md",
    "CODE_OF_CONDUCT.md",
    "CODE_OF_CONDUCT.zh.md",
    "CONTRIBUTING.md",
    "CONTRIBUTING.zh.md",
    "SECURITY.md",
    "SECURITY.zh.md",
]


class PortableSpecTests(unittest.TestCase):
    def test_spec_exists(self):
        self.assertTrue(SPEC.is_file(), f"缺少 {SPEC.name}，便携版无法复现构建")

    def test_spec_bundles_every_required_static_file(self):
        text = SPEC.read_text(encoding="utf-8")
        for rel in REQUIRED_STATIC:
            self.assertIn(
                f'"{rel}"',
                text,
                f"spec 的 STATIC_FILES 缺少 {rel}，打包后该文件将 404",
            )

    def test_spec_does_not_bundle_credentials(self):
        text = SPEC.read_text(encoding="utf-8")
        # config.json holds real osu! OAuth credentials and must stay outside
        # the bundle; serve.py reads it from next to the executable at runtime.
        self.assertNotIn('"config.json"', text)
        for marker in ("clientSecret", "client_secret"):
            self.assertNotIn(marker, text)

    def test_spec_runs_serve_py(self):
        text = SPEC.read_text(encoding="utf-8")
        self.assertIn('"serve.py"', text)


class PagesWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.text = WORKFLOW.read_text(encoding="utf-8")

    def test_workflow_exists(self):
        self.assertTrue(WORKFLOW.is_file())

    def test_publishes_only_the_staged_site(self):
        self.assertIn("path: _site", self.text,
                      "Pages 应只发布 _site 暂存目录，而非整个仓库根目录")
        self.assertNotIn("path: .", self.text,
                         "path: . 会把 tests/、scripts/、serve.py 一并公开")

    def test_stage_step_copies_required_files(self):
        for rel in REQUIRED_STATIC:
            base = os.path.basename(rel)
            self.assertIn(base, self.text,
                          f"暂存步骤未包含 {base}，部署后站点会缺文件")

    def test_never_publishes_sensitive_files(self):
        for rel in NEVER_PUBLISH:
            base = os.path.basename(rel)
            # The file may appear in a comment-free way only if it is NOT
            # copied into _site; assert the copy loop does not mention it.
            for line in self.text.splitlines():
                stripped = line.strip()
                if stripped.startswith("cp "):
                    self.assertNotIn(base, stripped,
                                     f"{rel} 不应被复制进公开的 Pages 产物")


class StagingConsistencyTests(unittest.TestCase):
    """The staged site must contain every local asset the pages reference."""

    def test_pages_only_reference_staged_files(self):
        staged = set(REQUIRED_STATIC)
        pattern = re.compile(r'(?:href|src)="([^"#?]+)(?:\?[^"]*)?"')
        for page in ("index.html", "personal.html", "personal-en.html"):
            html = (ROOT / page).read_text(encoding="utf-8")
            for ref in pattern.findall(html):
                if ref.startswith(("http://", "https://", "data:", "//")):
                    continue
                if ref.startswith("personal.html") or ref.startswith("index.html"):
                    self.assertIn(ref, staged, f"{page} 引用了未暂存的 {ref}")
                    continue
                self.assertIn(ref, staged, f"{page} 引用了未暂存的 {ref}")


class DatasetRebuildWorkflowTests(unittest.TestCase):
    def test_uses_secrets_and_never_hardcodes_credentials(self):
        workflow = ROOT / ".github" / "workflows" / "rebuild-dataset.yml"
        self.assertTrue(workflow.is_file(), "缺少数据集自动重建 workflow")
        text = workflow.read_text(encoding="utf-8")
        self.assertIn("secrets.OSU_CLIENT_ID", text)
        self.assertIn("secrets.OSU_CLIENT_SECRET", text)
        self.assertIn("scripts/build_dataset.py", text)
        self.assertIn("scripts/validate_dataset.py", text)
        self.assertIn("workflow_dispatch", text)
        self.assertIn("schedule", text)
        self.assertIn("contents: write", text)
        # GITHUB_TOKEN pushes do not trigger on:push workflows -> explicit dispatch
        self.assertIn("actions: write", text)
        self.assertIn("gh workflow run pages.yml", text)
        # never triggered by push (only schedule/manual) and no literal credentials
        self.assertNotIn("  push:", text)
        for marker in ("client_secret\"", "clientSecret\""):
            self.assertNotIn(marker, text)


class AssetsStagingSafetyTests(unittest.TestCase):
    def test_assets_directory_contains_only_png_images(self):
        assets = ROOT / "assets"
        if not assets.exists():
            return
        for p in assets.iterdir():
            self.assertTrue(p.is_file(), f"{p} 应是普通文件")
            self.assertEqual(p.suffix.lower(), ".png", f"assets/ 只允许 PNG 图片（Pages 仅复制 *.png）：{p.name}")


if __name__ == "__main__":
    unittest.main()
