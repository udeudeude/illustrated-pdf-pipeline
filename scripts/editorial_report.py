"""Flexible editorial report: substantive narrative, evidence tables and genuine photos.

A report is not a one-image-per-chapter essay. The same researched material
produces two distinctly composed editions; neither embeds remote image links.
"""
import json
import re
from pathlib import Path
from xml.sax.saxutils import escape
from urllib.parse import urlsplit
from PIL import Image as PILImage, ImageOps
import fitz
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph,
                               Spacer, Table, LongTable, TableStyle, KeepTogether,
                               Image as FlowImage, HRFlowable)
from scripts.acquire_assets import acquire

PAGE_W, PAGE_H = letter
MARGIN = 47
CONTENT_W = PAGE_W - 2*MARGIN


def fonts():
    candidates = {
        "StudySans": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "StudyBold": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "StudySerif": "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    }
    for name,path in candidates.items():
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name,path))


class GrayCanvas(Canvas):
    """Emit actual grayscale vector operators rather than RGB neutral colors."""
    def setFillColor(self, color, *args):
        if hasattr(color, "red"):
            if max(color.red,color.green,color.blue)-min(color.red,color.green,color.blue)>0.0001:
                raise ValueError("Colored fill in black-ink report")
            return self.setFillGray(color.red)
        return super().setFillColor(color,*args)
    def setStrokeColor(self, color, *args):
        if hasattr(color, "red"):
            if max(color.red,color.green,color.blue)-min(color.red,color.green,color.blue)>0.0001:
                raise ValueError("Colored stroke in black-ink report")
            return self.setStrokeGray(color.red)
        return super().setStrokeColor(color,*args)


class ReportDoc(BaseDocTemplate):
    def __init__(self, path, title, monochrome, has_photos):
        super().__init__(str(path), pagesize=letter, leftMargin=MARGIN, rightMargin=MARGIN,
                         topMargin=64, bottomMargin=60, title=title,
                         author="Illustrated PDF Publishing")
        self.short_title=title[:62]
        self.mono=monochrome
        self.has_photos=has_photos
        frame=Frame(MARGIN,60,CONTENT_W,PAGE_H-125,leftPadding=0,rightPadding=0,
                    topPadding=0,bottomPadding=0,id="normal")
        self.addPageTemplates(PageTemplate(id="all",frames=frame,onPage=self.decorate))
        self.heading_id=0
    def decorate(self,c,doc):
        if self.mono:
            c.setStrokeGray(.70);c.setFillGray(.1)
        else:
            c.setStrokeColor(colors.HexColor("#A9BBB9"))
            c.setFillColor(colors.HexColor("#1F353D"))
        c.setLineWidth(.6);c.line(MARGIN, PAGE_H-46, PAGE_W-MARGIN, PAGE_H-46)
        c.setFont("StudyBold",7.7)
        c.drawString(MARGIN,PAGE_H-36, "RESEARCH REPORT  /  "+("ILLUSTRATED" if self.has_photos else "TEXT EDITION"))
        c.setFont("StudySans",7.2)
        c.drawRightString(PAGE_W-MARGIN,PAGE_H-36,f"{doc.page:02d}")
        c.setFont("StudySans",7.1)
        c.drawString(MARGIN,33,self.short_title)
        c.line(MARGIN,46,PAGE_W-MARGIN,46)
    def afterFlowable(self,flowable):
        if getattr(flowable,"_bookmark_label",None):
            self.heading_id+=1
            key=f"section-{self.heading_id}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(flowable._bookmark_label,key,level=0)


def validate(spec):
    if spec.get("type")!="editorial_report":raise ValueError("type must be editorial_report")
    if not isinstance(spec.get("sections"),list) or not 1<=len(spec["sections"])<=16:
        raise ValueError("Report requires 1-16 narrative sections")
    if not isinstance(spec.get("assets",[]),list) or len(spec.get("assets",[]))>6:
        raise ValueError("Report supports at most six genuine photos")
    for i,section in enumerate(spec["sections"],1):
        if not isinstance(section,dict) or not section.get("title"):
            raise ValueError(f"Missing heading in section {i}")
        if not (isinstance(section.get("paragraphs"),list)
                and section["paragraphs"]
                and all(isinstance(s,str) and s.strip() for s in section["paragraphs"])):
            raise ValueError(f"Section {i} needs authored paragraphs")
        if len(section["paragraphs"])>15:raise ValueError("Too many paragraphs in section")
    if not isinstance(spec.get("summary",""),str):raise ValueError("Summary must be text")
    comp=spec.get("comparison")
    if comp is not None:
        if not isinstance(comp,dict) or not 2<=len(comp.get("columns",[]))<=5:
            raise ValueError("Comparison needs 2-5 columns")
        if len(comp.get("rows",[]))>40 or any(
                not isinstance(r,list) or len(r)!=len(comp["columns"])
                for r in comp.get("rows",[])):
            raise ValueError("Comparison rows must match the column count")
    if spec.get("black_ink") not in (None,True,False):
        raise ValueError("black_ink must be a boolean")
    sources=spec.get("research_sources",[])
    if not isinstance(sources,list) or len(sources)>16:
        raise ValueError("research_sources must be a list of at most sixteen entries")
    for source in sources:
        if not isinstance(source,dict) or not isinstance(source.get("title"),str) or not source["title"].strip():
            raise ValueError("Each research source must have a title")
        url=source.get("url")
        if not isinstance(url,str) or not urlsplit(url).scheme=="https" or not urlsplit(url).hostname:
            raise ValueError("Research source URLs must be absolute HTTPS links")
    if spec.get("comparison_position","before_sections") not in ("before_sections","after_sections"):
        raise ValueError("comparison_position must be before_sections or after_sections")
    placement=spec.get("figure_placement","opening_gallery")
    if placement not in ("opening_gallery","in_context"):
        raise ValueError("figure_placement must be opening_gallery or in_context")
    figures=[]
    for section in spec["sections"]:
        if "figure" in section:
            index=section["figure"]
            if not isinstance(index,int) or isinstance(index,bool) or index<0 or index>=len(spec.get("assets",[])):
                raise ValueError("Section figure must index a real photographic asset")
            figures.append(index)
    if placement=="in_context":
        if len(figures)!=len(set(figures)) or sorted(figures)!=list(range(len(spec.get("assets",[])))):
            raise ValueError("Every in-context photograph needs one unique section figure reference")
    elif figures:
        raise ValueError("Section figure references require figure_placement=in_context")


def style_set(mono):
    gray=colors.Color(.12,.12,.12)
    ink=gray if mono else colors.HexColor("#1C3139")
    muted=colors.Color(.35,.35,.35) if mono else colors.HexColor("#5B6D73")
    accent=colors.Color(.12,.12,.12) if mono else colors.HexColor("#9B4B35")
    face="StudySerif" if mono else "StudySans"
    return {
        "title":ParagraphStyle("title",fontName="StudySerif",fontSize=31 if mono else 30,
                               leading=37 if mono else 35,textColor=ink,spaceAfter=11),
        "subtitle":ParagraphStyle("subtitle",fontName=face,fontSize=12.2,leading=17.5,
                                  textColor=muted,spaceAfter=14),
        "eyebrow":ParagraphStyle("eyebrow",fontName="StudyBold",fontSize=8,leading=11,
                                 textColor=accent,spaceAfter=11),
        "section":ParagraphStyle("section",fontName="StudySerif",fontSize=19 if mono else 17.5,
                                 leading=24,textColor=ink,spaceBefore=19,spaceAfter=8,
                                 keepWithNext=True),
        "text":ParagraphStyle("text",fontName="StudySerif",fontSize=11.2 if mono else 10.8,
                              leading=16.5,textColor=ink,spaceAfter=8,
                              allowOrphans=0,allowWidows=0),
        "bullet":ParagraphStyle("bullet",fontName="StudySans",fontSize=9.5,leading=14,
                                textColor=ink,leftIndent=15,firstLineIndent=-13,spaceAfter=6),
        "caption":ParagraphStyle("caption",fontName="StudySans",fontSize=8.2,
                                 leading=11,textColor=muted,spaceBefore=5,spaceAfter=9),
        "tablehead":ParagraphStyle("tablehead",fontName="StudyBold",fontSize=8.3,
                                   leading=11,textColor=colors.black if mono else colors.white),
        "tablecell":ParagraphStyle("tablecell",fontName="StudySans",fontSize=8.6,
                                   leading=12,textColor=ink),
        "subhead":ParagraphStyle("subhead",fontName="StudyBold",fontSize=8.5,
                                 leading=12,textColor=accent,spaceBefore=14,spaceAfter=6)
    }


def photograph(path, max_width, max_height, mono, output):
    with PILImage.open(path) as orig:
        img=ImageOps.exif_transpose(orig)
        img.load()
        if mono:
            img=ImageOps.autocontrast(ImageOps.grayscale(img),cutoff=.35)
            prepared=output/("gray-"+Path(path).name)
            img.save(prepared,"JPEG",quality=90,optimize=True)
            path=prepared
        w,h=img.size
    ratio=min(max_width/w,max_height/h)
    return FlowImage(str(path),width=round(w*ratio,2),height=round(h*ratio,2))


def build_edition(spec,photos,outfile,mono=False):
    fonts()
    st=style_set(mono)
    outdir=Path(outfile).parent
    doc=ReportDoc(outfile,spec["title"],mono,bool(photos))
    story=[]
    p=lambda t,k:Paragraph(escape(str(t)),st[k])
    story += [p(spec.get("kicker","DOCUMENTARY / FIELD NOTES").upper(),"eyebrow"),
              p(spec["title"],"title")]
    if spec.get("subtitle"):story.append(p(spec["subtitle"],"subtitle"))
    if spec.get("summary"):
        story.append(p(spec["summary"],"text"))
    # The color report uses a restrained diptych. Its monochrome counterpart
    # uses individually prepared large photographic plates in a linear sequence.
    if photos and spec.get("figure_placement","opening_gallery")=="opening_gallery":
        story.append(Spacer(1,10))
        # Two independent documentary grids: the print plates are taller,
        # separately prepared in grayscale, and have no colored ground.
        # Pairing avoids stranded photo-only pages in short reports.
        for idx in range(0,len(photos),2):
            pair=photos[idx:idx+2]
            cells=[]
            for entry in pair:
                img=photograph(outdir/entry["file"],238,208 if mono else 176,mono,outdir)
                cells.append([img,p(entry["label"],"caption")])
            if len(cells)==1:cells.append([])
            row=Table([[cells[0],cells[1]]],colWidths=[CONTENT_W/2]*2,
                      hAlign="LEFT",style=TableStyle([
                      ("VALIGN",(0,0),(-1,-1),"TOP"),
                      ("LEFTPADDING",(0,0),(-1,-1),5),
                      ("RIGHTPADDING",(0,0),(-1,-1),5),
                      ("TOPPADDING",(0,0),(-1,-1),6),
                      ("BOTTOMPADDING",(0,0),(-1,-1),5)]))
            story.append(KeepTogether([row,Spacer(1,6)]))
    if spec.get("findings"):
        story.append(p("KEY FINDINGS","subhead"))
        for item in spec["findings"]:
            story.append(p("• "+str(item),"bullet"))
    comp=spec.get("comparison")
    comparison_elements=[]
    if comp and comp.get("rows"):
        comparison_elements.append(p(comp.get("title","Comparison"),"section"))
        columns=comp["columns"]
        widths=[CONTENT_W*.24]+[CONTENT_W*.76/(len(columns)-1)]*(len(columns)-1)
        # Divide dense evidence into deliberately readable panels.  A single
        # 15-row LongTable used to be pushed past a largely empty page, then
        # left a lone repeated-header row on an extra final page.  The smaller
        # panels can occupy the remaining column while retaining headers.
        rows=comp["rows"]
        panels=[]
        if len(rows)<=10:
            panels=[rows]
        else:
            first=min(6,len(rows)-9)
            panels.append(rows[:first])
            remaining=rows[first:]
            while remaining:
                panel_size=min(9,len(remaining))
                if len(remaining)-panel_size==1:
                    panel_size-=1
                panels.append(remaining[:panel_size])
                remaining=remaining[panel_size:]
        for panel_number,panel_rows in enumerate(panels):
            data=[[p(x,"tablehead") for x in columns]]
            for row in panel_rows:
                data.append([p(x,"tablecell") for x in row])
            table=LongTable(data,colWidths=widths,repeatRows=1,hAlign="LEFT",
                            splitByRow=1)
            table.setStyle(TableStyle([
                ("BACKGROUND",(0,0),(-1,0),colors.Color(.2,.2,.2) if mono else colors.HexColor("#244452")),
                ("BACKGROUND",(0,1),(-1,-1),colors.white),
                ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
                ("TOPPADDING",(0,0),(-1,-1),6),
                ("BOTTOMPADDING",(0,0),(-1,-1),6),
                ("LEFTPADDING",(0,0),(-1,-1),8),
                ("RIGHTPADDING",(0,0),(-1,-1),8),
                ("LINEBELOW",(0,1),(-1,-1),.4,colors.Color(.78,.78,.78)),
            ]))
            comparison_elements.append(table)
            if panel_number < len(panels)-1:
                comparison_elements.append(Spacer(1,6))
    if spec.get("comparison_position","before_sections")=="before_sections":
        story.extend(comparison_elements)
    for index,section in enumerate(spec["sections"]):
        heading=p(section["title"],"section")
        heading._bookmark_label=section["title"]
        # Keep the heading attached to its first paragraph, not to the entire
        # chapter. Long chapters must flow across pages without huge gaps.
        story.append(heading)
        story.append(p(section["paragraphs"][0],"text"))
        if spec.get("figure_placement")=="in_context" and "figure" in section:
            entry=photos[section["figure"]]
            plate=photograph(outdir/entry["file"],CONTENT_W*.94,
                             266 if mono else 248,mono,outdir)
            plate.hAlign="CENTER"
            caption=p(f"FIGURE {section['figure']+1:02d}  /  {entry['label']}","caption")
            story.append(KeepTogether([Spacer(1,9),plate,caption,Spacer(1,7)]))
        for block in section["paragraphs"][1:]:
            story.append(p(block,"text"))
        for fact in section.get("points",[]):
            story.append(p("• "+str(fact),"bullet"))
        if index==len(spec["sections"])-1 and spec.get("closing_note"):
            story.extend([p("A FINAL NOTE","subhead"),p(spec["closing_note"],"text")])
    if spec.get("comparison_position")=="after_sections":
        story.extend(comparison_elements)
    maker=(lambda *args,**kwargs:GrayCanvas(*args,**kwargs)) if mono else Canvas
    doc.build(story,canvasmaker=maker)
    with fitz.open(outfile) as pdf:
        if not pdf.page_count or any(not page.get_text().strip() for page in pdf):
            raise ValueError("Report contains blank page")
        embedded={img[0] for page in pdf for img in page.get_images(full=True)}
        if len(embedded)<len(photos):
            raise ValueError("Missing photographic embedding")
        if mono:
            for xref in embedded:
                obj=pdf.xref_object(xref)
                if "/DeviceGray" not in obj or "/DeviceRGB" in obj:
                    raise ValueError("Black-ink photograph is not grayscale")
            for page in pdf:
                for xref in page.get_contents():
                    raw=pdf.xref_stream(xref)
                    if re.search(rb"(?<![A-Za-z])(?:rg|RG|k|K)(?![A-Za-z])",raw):
                        raise ValueError("Non-black vector ink in print edition")
        return {"file":Path(outfile).name,"pages":pdf.page_count,
                "embedded_images":len(embedded),"bookmarks":len(pdf.get_toc())}


def publish_report(spec_file,dest):
    spec=json.loads(Path(spec_file).read_text(encoding="utf-8"))
    validate(spec)
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    photos=acquire(spec_file,dest) if spec.get("assets") else []
    if not photos:
        (dest/"image-sources.txt").write_text(
            "No external images used; this is a text-led report.\n",encoding="utf-8")
    if spec.get("research_sources"):
        notes=["Research sources for "+spec["title"],"",
               "Editorial fact-check sources; source listing does not certify accuracy.",""]
        for source in spec["research_sources"]:
            notes.extend([source["title"],source["url"],""])
        (dest/"research-sources.txt").write_text("\n".join(notes),encoding="utf-8")
    result=[build_edition(spec,photos,dest/spec["output"],mono=False)]
    if spec.get("black_ink"):
        print_name=Path(spec["output"]).stem+"-black-ink.pdf"
        result.append(build_edition(spec,photos,dest/print_name,mono=True))
    (dest/"editorial-report-audit.json").write_text(
        json.dumps({"editions":result,"actual_photographs":len(photos),
                    "same_photo_sources":True,"monochrome_independent_layout":bool(spec.get("black_ink")),
                    "human_review_complete":False},indent=2),encoding="utf-8")
    return {"publications":result,"sources":"image-sources.txt",
            "research_sources":"research-sources.txt" if spec.get("research_sources") else None}

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("spec")
    parser.add_argument("--output",default="output/report")
    args=parser.parse_args()
    print(json.dumps(publish_report(args.spec,args.output),indent=2))
