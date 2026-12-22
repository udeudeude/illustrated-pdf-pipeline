"""Server-side acceptance checks against an explicitly authored layout contract.

Do not infer aesthetics or permission from this mechanical audit.
"""
import fitz


def inspect(path, rules):
    if not isinstance(rules, dict):
        raise ValueError('layout_contract must be an object')
    errors = []
    with fitz.open(path) as doc:
        if 'page_count' in rules and len(doc) != rules['page_count']:
            errors.append('page count differs from contract')
        text = '\n'.join(page.get_text() for page in doc).casefold()
        for token in rules.get('required_text', []):
            if token.casefold() not in text:
                errors.append(f'missing required text: {token}')
        images = {i['xref'] for p in doc for i in p.get_image_info(xrefs=True) if i.get('xref',0)>0}
        if len(images) < rules.get('min_distinct_images',0):
            errors.append('too few distinct visible raster images')
        for num in rules.get('required_image_pages', []):
            if not isinstance(num,int) or not 1<=num<=len(doc):
                errors.append(f'invalid image page {num}')
            elif not doc[num-1].get_image_info():
                errors.append(f'page {num}: missing requested picture')
        for rule in rules.get('pages', []):
            num=rule.get('page')
            if not isinstance(num,int) or not 1<=num<=len(doc):
                errors.append(f'invalid page number {num}')
                continue
            page=doc[num-1]
            for heading in rule.get('headings', []):
                label=heading['text']
                spans=page.search_for(label)
                if not spans:
                    errors.append(f'page {num}: missing heading {label}')
                    continue
                span=spans[0]
                cx=(span.x0+span.x1)/2
                column=heading.get('column')
                if column=='left' and cx>=page.rect.width*.54:
                    errors.append(f'page {num}: heading not in left column: {label}')
                if column=='right' and cx<=page.rect.width*.48:
                    errors.append(f'page {num}: heading not in right column: {label}')
                if heading.get('light_neutral_title_band'):
                    cy=(span.y0+span.y1)/2
                    found=False
                    for item in page.get_drawings():
                        rgb=item.get('fill')
                        if not rgb or len(rgb)<3 or max(rgb[:3])-min(rgb[:3])>.09:
                            continue
                        if not .65<=sum(rgb[:3])/3<=.985:
                            continue
                        rect=item['rect']
                        if rect.width<page.rect.width*.24 or not 13<=rect.height<=100:
                            continue
                        if rect.x0-2<=cx<=rect.x1+2 and rect.y0-6<=cy<=rect.y1+6:
                            found=True
                            break
                    if not found:
                        errors.append(f'page {num}: heading lacks neutral title block: {label}')
            label=rule.get('bottom_label')
            if label:
                matches=page.search_for(label)
                if not matches:
                    errors.append(f'page {num}: footer label missing: {label}')
                elif matches[0].y0/page.rect.height < rule.get('bottom_label_min_y_fraction',.78):
                    errors.append(f'page {num}: footer label floats too high: {label}')
    return errors
