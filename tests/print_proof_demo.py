"""Exercise a true print edition using the two original live-image bytes.

Reuse acquired online images instead of downloading duplicate assets, and
check printed geometry, links, fonts, resolution and vector rendering.
"""
import json, shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz
import publish
from scripts.verify_publication import main as verify

base=Path("output")
manifest=json.loads((base/"manifest.json").read_text())
photos=[base/"image_01.jpg",base/"image_02.jpg"]
assert all(p.exists() for p in photos), "Build the live main publication first"
spec_path=Path("examples/print-radio-star-fountain.json")
spec=json.loads(spec_path.read_text())

with tempfile.TemporaryDirectory(prefix="illustrated-print-") as directory:
    tmp=Path(directory)
    old_root,old_acquire=publish.ROOT,publish.acquire
    publish.ROOT=tmp
    def fixture_acquire(item,index,rights_policy='review'):
        return photos[index-1].resolve(),dict(manifest["images"][index-1])
    publish.acquire=fixture_acquire
    try:
        publish.publication(spec)
        target=tmp/"print-study.pdf"
        press=tmp/"press-print-study.pdf"
        report=json.loads((tmp/"press_preflight.json").read_text())
        verify(target,spec_path,tmp/"manifest.json")
        src,proof=fitz.open(target),fitz.open(press)
        assert src.page_count==proof.page_count==3
        assert len(src.get_toc())==len(proof.get_toc())==2
        assert len(src[0].get_images(full=True))==2, "Print cover lost its two photographic plates"
        assert len(proof[0].get_images(full=True))==2, "Imposition lost cover photographs"
        assert sum(len(p.get_links()) for p in src)==sum(len(p.get_links()) for p in proof)
        assert len(proof[0].get_links())==2, "Contents links lost on press conversion"
        assert all(p.bleedbox.width>p.trimbox.width for p in proof)
        assert all(p.mediabox.width>p.bleedbox.width for p in proof)
        assert all(any(b['type']==0 for b in p.get_text('dict')['blocks']) for p in proof)
        assert any(x['type']=='untagged_pdf' for x in report['issues'])
        assert report['pdf_x_compliant'] is False
        assert report['color_profile_conversion']=='not_performed'
        assert len(report['raster_color_management'])==2
        assert all(row['audit']['output_profile']=='sRGB IEC61966-2.1'
                   for row in report['raster_color_management'])
        assert all(row['audit']['operation'] in
                   ('embedded_icc_transformed_to_srgb','untagged_rgb_assumed_srgb')
                   for row in report['raster_color_management'])
        assert report['pdf_x_compliant'] is False, "Source-photo normalization is not PDF/X"
        assert report['image_placements']
        low_resolution=[finding for finding in report['issues']
                        if finding['type']=='low_image_resolution']
        assert not low_resolution, (
            "Print publisher must choose adequate original pixels or "
            f"reduce physical placement, not silently upscale: {low_resolution}")
        assert all(placement['effective_ppi'] >= spec['press']['min_effective_ppi']
                   for placement in report['image_placements']), report['image_placements']
        assert report['preserved_links']==sum(len(p.get_links()) for p in src)
        qa=base/"qa_print"
        qa.mkdir(exist_ok=True)
        for name in ("print-study.pdf","press-print-study.pdf","press_preflight.json"):
            shutil.copy2(tmp/name,qa/name)
        for i,p in enumerate(proof):
            p.get_pixmap(matrix=fitz.Matrix(1.25,1.25),alpha=False).save(
                str(qa/f"print-proof-page-{i+1:02d}.png"))
        print("PRINT PROOF VERIFIED",src.page_count,"pages,",
              report["preserved_links"],"links,",
              len(report["image_placements"]),"image placements; review status",
              report["status"])
    finally:
        publish.ROOT=old_root
        publish.acquire=old_acquire
