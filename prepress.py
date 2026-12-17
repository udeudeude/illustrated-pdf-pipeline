"""PDF print-proof imposition and preflight: vector-preserving, NOT PDF/X.

Produces a printable production proof with CropBox/MediaBox, TrimBox,
BleedBox and crop marks. Bleed is RESERVED, never fabricated by stretching
artwork or extrapolating pixels. Press-specific output-intent conversion
and accessibility tagging are not claimed.
"""
import json
from pathlib import Path
import fitz

PT_PER_MM = 72 / 25.4

def mm(value):
    return float(value) * PT_PER_MM

def inspect_pdf(source, min_effective_ppi=240, safe_mm=8):
    """Measure image effective resolution, actually used fonts, safe zones."""
    doc = fitz.open(str(source)) if not isinstance(source, fitz.Document) else source
    min_effective_ppi = int(min_effective_ppi)
    if not 36 <= min_effective_ppi <= 1200:
        raise ValueError('min_effective_ppi must be between 36 and 1200')
    if not 0 <= safe_mm <= 30:
        raise ValueError('safe_mm must be between 0 and 30')
    issues, image_placements, fonts = [], [], {}
    for index, page in enumerate(doc):
        bounds=page.rect
        used={span['font'] for block in page.get_text('dict')['blocks']
              if block.get('type')==0 for line in block.get('lines',[])
              for span in line.get('spans',[])}
        for row in page.get_fonts(full=True):
            xref,ext,_kind,name=row[:4]
            normalized=name.split('+',1)[-1] if '+' in name else name
            if name in used or normalized in used:
                record=fonts.setdefault(normalized,{'name':normalized,
                    'embedded':ext!='n/a' and xref>0,'pages':[]})
                record['pages'].append(index+1)
                record['embedded'] &= ext!='n/a' and xref>0
        margin=mm(safe_mm)
        for word in page.get_text('words'):
            x0,y0,x1,y1=word[:4]
            if (x0<margin-1 or y0<margin-1 or
                x1>bounds.width-margin+1 or y1>bounds.height-margin+1):
                if sum(i['type']=='text_safe_zone' for i in issues)<20:
                    issues.append({'type':'text_safe_zone','page':index+1,
                        'text':str(word[4])[:50],
                        'bounds_pt':[round(v,1) for v in (x0,y0,x1,y1)]})
        for info in page.get_images(full=True):
            xref=info[0]
            img=doc.extract_image(xref)
            if not img: continue
            iw,ih=img['width'],img['height']
            for rect in page.get_image_rects(xref):
                pw=round(iw*72/rect.width,1) if rect.width else 0
                ph=round(ih*72/rect.height,1) if rect.height else 0
                effective=min(pw,ph)
                image_placements.append({'page':index+1,'xref':xref,
                    'pixels':[iw,ih], 'placed_points':[round(rect.width,2),round(rect.height,2)],
                    'effective_ppi':effective,'passes':effective>=min_effective_ppi})
                if effective<min_effective_ppi:
                    issues.append({'type':'low_image_resolution','page':index+1,
                        'xref':xref,'effective_ppi':effective,
                        'minimum_ppi':min_effective_ppi})
    for font in fonts.values():
        if not font['embedded']:
            issues.append({'type':'unembedded_used_font',
                'font':font['name'],'pages':font['pages']})
    tagged='/StructTreeRoot' in doc.xref_object(doc.pdf_catalog())
    if not tagged:
        issues.append({'type':'untagged_pdf',
            'detail':'Searchable text does not establish accessible semantic reading order'})
    return {'pages':len(doc),
        'page_size_pt':[round(doc[0].rect.width,2),round(doc[0].rect.height,2)] if doc.page_count else [],
        'min_effective_ppi':min_effective_ppi,
        'image_placements':image_placements, 'fonts':list(fonts.values()),
        'tagged':tagged, 'links':sum(len(p.get_links()) for p in doc),
        'bookmarks':len(doc.get_toc()),'issues':issues}

def make_print_proof(source, destination, *, bleed_mm=3, crop_marks=True,
                     min_effective_ppi=240, safe_mm=8, strict=False,
                     report_path=None):
    """Add printer marks and proper page boxes while preserving vectors and links."""
    if not 0 <= float(bleed_mm) <= 8:
        raise ValueError('bleed_mm must be between 0 and 8')
    bleed=mm(bleed_mm)
    source,destination=Path(source),Path(destination)
    if source.resolve()==destination.resolve():
        raise ValueError('Source and output must differ')
    src=fitz.open(str(source))
    if not src.page_count: raise ValueError('PDF contains no pages')
    before=inspect_pdf(src,min_effective_ppi,safe_mm)
    blocking=[i for i in before['issues'] if i['type'] in (
        'low_image_resolution','unembedded_used_font','text_safe_zone')]
    if strict and blocking:
        raise RuntimeError(f'Print proof rejected: {len(blocking)} preflight findings')
    # Marks sit outside bleed; all original page content stays vector/text.
    outer=bleed+(mm(10) if crop_marks else mm(2))
    doc=fitz.open()
    preserved_links=0
    for index,original in enumerate(src):
        W,H=original.rect.width,original.rect.height
        page=doc.new_page(width=W+2*outer,height=H+2*outer)
        trim=fitz.Rect(outer,outer,outer+W,outer+H)
        bleedbox=fitz.Rect(trim.x0-bleed,trim.y0-bleed,trim.x1+bleed,trim.y1+bleed)
        page.show_pdf_page(trim,src,index,keep_proportion=False)
        if crop_marks:
            stroke=(0.28,0.28,0.28)
            gap,length=mm(2),mm(6)
            for x in (trim.x0,trim.x1):
                for y,sign in ((trim.y0,-1),(trim.y1,+1)):
                    start=y+sign*(bleed+gap)
                    page.draw_line(fitz.Point(x,start),fitz.Point(x,start+sign*length),
                                   color=stroke,width=.35,overlay=True)
            for y in (trim.y0,trim.y1):
                for x,sign in ((trim.x0,-1),(trim.x1,+1)):
                    start=x+sign*(bleed+gap)
                    page.draw_line(fitz.Point(start,y),fitz.Point(start+sign*length,y),
                                   color=stroke,width=.35,overlay=True)
        page.set_trimbox(trim)
        page.set_bleedbox(bleedbox)
    # Forward GoTo links require ALL target pages to exist before insertion.
    for index,original in enumerate(src):
        page=doc[index]
        for link in original.get_links():
            kind=link.get('kind')
            r=link['from']
            origin=fitz.Rect(r.x0+outer,r.y0+outer,r.x1+outer,r.y1+outer)
            if kind==fitz.LINK_URI:
                new={'kind':fitz.LINK_URI,'from':origin,'uri':link['uri']}
            elif kind==fitz.LINK_GOTO:
                if not isinstance(link.get('page'),int) or link['page']<0:
                    raise ValueError(f'Unresolved GoTo destination, page {index+1}: {link}')
                to=link.get('to') or fitz.Point(0,0)
                new={'kind':fitz.LINK_GOTO,'from':origin,'page':link['page'],
                     'to':fitz.Point(to.x+outer,to.y+outer)}
            elif kind==fitz.LINK_NAMED and str(link.get('page','')).isdigit():
                # ReportLab emits /Fit named destinations as page='2'.
                target=int(link['page'])-1
                if not 0<=target<src.page_count:
                    raise ValueError(f'Invalid named destination page: {link}')
                new={'kind':fitz.LINK_GOTO,'from':origin,'page':target,
                     'to':fitz.Point(outer,outer)}
            else:
                raise ValueError(f'Unsupported link cannot be preserved on page {index+1}: {link}')
            page.insert_link(new)
            preserved_links+=1
    if src.get_toc(): doc.set_toc(src.get_toc())
    meta=dict(src.metadata)
    meta['subject']='Trimmed print production proof; not PDF/X certified'
    doc.set_metadata(meta)
    destination.parent.mkdir(parents=True,exist_ok=True)
    doc.save(str(destination),garbage=4,deflate=True)
    doc.close()
    output=fitz.open(str(destination))
    if output.page_count!=src.page_count or len(output.get_toc())!=len(src.get_toc()):
        raise RuntimeError('Page count or outlines lost in print proof')
    actual_links=sum(len(p.get_links()) for p in output)
    if actual_links!=preserved_links:
        raise RuntimeError(f'Lost hyperlinks: {actual_links}/{preserved_links}')
    for index,page in enumerate(output):
        required=src[index].rect
        trim,bleed_rect=page.trimbox,page.bleedbox
        if abs(trim.width-required.width)>.2 or abs(trim.height-required.height)>.2:
            raise RuntimeError(f'Wrong trim size on page {index+1}')
        if abs(bleed_rect.width-trim.width-2*bleed)>.2:
            raise RuntimeError(f'Wrong bleed box on page {index+1}')
        if sorted(page.get_text().split())!=sorted(src[index].get_text().split()):
            raise RuntimeError(f'Searchable text lost on page {index+1}')
    output.close()
    src.close()
    report={**before,'source':str(source),'print_proof':str(destination),
        'bleed_mm':float(bleed_mm),'crop_marks':bool(crop_marks),
        'safe_mm':float(safe_mm),'strict':bool(strict),
        'preserved_links':preserved_links,
        'full_bleed_artwork':False,'pdf_x_compliant':False,
        'color_profile_conversion':'not_performed',
        'status':'passed' if not blocking else 'review_required',
        'warnings':[
            f'{len(blocking)} findings affect commercial-print review' if blocking else
            'No blocking placement/font/safe-zone findings; independent preflight still required',
            'Bleed region is reserved, not automatically painted with extrapolated image data.']}
    if report_path: Path(report_path).write_text(json.dumps(report,indent=2))
    return report
