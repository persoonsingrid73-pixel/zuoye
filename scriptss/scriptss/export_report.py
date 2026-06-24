#!/usr/bin/env python3
from pathlib import Path
import markdown
from weasyprint import HTML

ROOT = Path(__file__).resolve().parents[1]
report = ROOT / "report/技术报告.md"
text = report.read_text()
figures = []
figure_specs = [
    ("物体 A：bonsai 3DGS 留出视角渲染", "outputs/asset_A/3dgs/test/ours_7000/renders/00000.png"),
    ("背景：garden 3DGS 留出视角渲染", "outputs/background/3dgs/test/ours_7000/renders/00000.png"),
    ("物体 C：Zero123++ 生成的六个一致目标视角", "outputs/asset_C/instantmesh/instant-mesh-large/images/rubber_duck_photo.png"),
    ("A/B/C 与 garden 的异构融合预览", "outputs/scene/final_scene_preview.png"),
]
sds_checks = list((ROOT / "outputs/asset_B/threestudio").glob("**/save/it*-0.png"))
if sds_checks:
    latest_sds = max(sds_checks, key=lambda p: p.stat().st_mtime)
    figure_specs.insert(2, ("物体 B：threestudio SDS 最终验证视角", str(latest_sds.relative_to(ROOT))))
for caption, rel in figure_specs:
    p = ROOT / rel
    if p.exists():
        figures.append(f'<figure><img src="{p.as_uri()}"><figcaption>{caption}</figcaption></figure>')
html_body = markdown.markdown(text, extensions=["tables", "fenced_code", "toc"])
css = """
@page { size: A4; margin: 18mm 17mm 20mm; @bottom-center { content: counter(page); font-size: 9pt; color:#666; } }
body { font-family: "Noto Sans CJK SC", "WenQuanYi Micro Hei", sans-serif; color:#202124; font-size:10.5pt; line-height:1.62; }
h1 { font-size:24pt; color:#163d2b; border-bottom:3px solid #67a47d; padding-bottom:8px; }
h2 { font-size:16pt; color:#22573d; margin-top:1.4em; border-bottom:1px solid #bdd5c5; }
h3 { font-size:12.5pt; color:#315f45; }
table { border-collapse:collapse; width:100%; font-size:8.8pt; margin:10px 0; }
th,td { border:1px solid #aebbb3; padding:5px 6px; vertical-align:top; }
th { background:#eaf3ed; }
code { font-family:monospace; background:#f3f5f4; padding:1px 3px; }
pre { background:#f3f5f4; padding:10px; white-space:pre-wrap; }
blockquote { border-left:4px solid #67a47d; margin-left:0; padding-left:12px; color:#39483f; }
figure { page-break-inside:avoid; margin:14px auto; text-align:center; }
figure img { max-width:94%; max-height:115mm; border:1px solid #bbb; }
figcaption { font-size:9pt; color:#555; margin-top:4px; }
"""
html = f"<!doctype html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{html_body}<h2>附：关键视觉结果</h2>{''.join(figures)}</body></html>"
(ROOT / "report/技术报告.html").write_text(html)
HTML(string=html, base_url=str(ROOT)).write_pdf(ROOT / "report/技术报告.pdf")
print(ROOT / "report/技术报告.pdf")
