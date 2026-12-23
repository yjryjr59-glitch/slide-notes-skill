"""Index PowerPoint and PDF slides for local visual reading."""
import posixpath
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile
from urllib.parse import unquote

P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'

def links(z, part):
    folder, leaf = posixpath.split(part)
    file = posixpath.join(folder, '_rels', leaf + '.rels')
    if file not in z.namelist():
        return {}
    out = {}
    for rel in ET.fromstring(z.read(file)):
        if rel.get('TargetMode') == 'External':
            continue
        target = posixpath.normpath(posixpath.join(folder, unquote(rel.get('Target')))).lstrip('/')
        if target in z.namelist():
            out[rel.get('Id')] = target
    return out

def read_pdf(path):
    """Read PDF slides visually. Prefer a local render of the source on a new run."""
    import hashlib, json
    digest = lambda data: hashlib.sha256(data).hexdigest()
    if path.stat().st_size > 100*1024**2:
        raise ValueError("Use a PDF excerpt under 100 MiB.")
    fingerprint = digest(path.read_bytes())
    cache = path.with_name(path.stem + '-pages')
    pages = []
    def add(label, data):
        idx = len(pages)+1
        pages.append(([f'PDF label {label} | Source SHA256 {fingerprint}'], {f'p{idx:02d}-img1.png':data}, []))
    try:
        import pymupdf
    except ImportError:
        pymupdf = None
    has_cache = cache.is_dir() and not cache.is_symlink()
    if has_cache:
        manifest = cache/'manifest.json'
        if manifest.is_symlink():
            raise ValueError('The PDF manifest must be local.')
        info = json.loads(manifest.read_text(encoding='utf-8'))
        if info.get('sha256')!=fingerprint or not info.get('pages'):
            raise ValueError('PDF and supplied page views do not match. Check the input.')
        for i,row in enumerate(info['pages'],1):
            view = cache/f'{i:02d}.png'
            if view.is_symlink() or view.stat().st_size>32*1024**2:
                raise ValueError('Need local page images below 32 MiB.')
            data = view.read_bytes()
            if digest(data)!=row['sha256'] or not data.startswith(b'\x89PNG\r\n\x1a\n'):
                raise ValueError(f'Check supplied PDF view {i}.')
            add(row['label'],data)
        if pymupdf is None:
            print('Using verified page views bound to this PDF. Compare visually with the source.')
            return pages
    if pymupdf is None:
        raise ValueError('For a new PDF, use a local Python with PyMuPDF or supply verified page views.')
    with pymupdf.open(path) as pdf:
        if pdf.needs_pass or not pdf.is_pdf or not len(pdf):
            raise ValueError('Need a valid unencrypted slide PDF.')
        if has_cache and len(pages)!=len(pdf):
            raise ValueError('Check the number of PDF views.')
        for i,page in enumerate(pdf,1):
            label = page.get_label() or str(i)
            scale = min(2, 2400 / max(1,page.rect.width,page.rect.height))
            pix = page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False,annots=False)
            if has_cache:
                data=pages[i-1][1][f'p{i:02d}-img1.png']
                if label!=str(info['pages'][i-1]['label']):
                    raise ValueError('Check PDF page labels.')
                if digest(pix.samples)!=info['pages'][i-1]['rgb']:
                    print(f'Renderer differs on page {i}. Use the verified view and compare to the PDF visually.')
            else:
                add(label,pix.tobytes('png'))
        print('Rendered',len(pdf),'PDF pages. Use the visual evidence for symbols, diagrams and table values.')
    return pages


def read_deck(file):
    if file.suffix.lower()==".pdf":
        return read_pdf(file)
    pages = []
    with ZipFile(file) as z:
        if sum(i.file_size for i in z.infolist()) > 100*1024**2:
            raise ValueError('Use a smaller deck (100 MiB expanded limit).')
        main = 'ppt/presentation.xml'
        part = links(z, main)
        for i, slide in enumerate(ET.fromstring(z.read(main)).findall(f'./{P}sldIdLst/{P}sldId'),1):
            slide_part = part[slide.get(R+'id')]
            rel = links(z, slide_part)
            xml = ET.fromstring(z.read(slide_part))
            text, media, flags = [], {}, []
            cells = {id(p) for table in xml.iter(A+'tbl') for p in table.iter(A+'p')}
            def words(item):
                return ' '.join(''.join(t.text or '' for t in p.iter(A+'t')).strip()
                                for p in item.iter(A+'p')).strip()
            for item in xml.iter():
                if item.tag == A+'tbl':
                    for row in item.findall(A+'tr'):
                        text.append(' | '.join(words(c) for c in row.findall(A+'tc')))
                elif item.tag == A+'p' and id(item) not in cells:
                    line = ''.join(n.text or '' for n in item.iter(A+'t')).strip()
                    if line:
                        text.append(line)
                elif item.tag == A+'blip':
                    img = rel.get(item.get(R+'embed'))
                    suffix = posixpath.splitext(img or '')[1].lower()
                    if suffix in ('.png','.jpg','.jpeg','.gif','.webp','.bmp'):
                        name = f'p{i:02d}-img{len(media)+1}{suffix}'
                        media[name] = z.read(img)
                    else:
                        flags.append('unresolved or non-raster image')
                elif item.tag.endswith(('}chart','}relIds','}oMath','}oleObj','}cxnSp')):
                    flags.append('complex content needs slide view')
            if not text and not media:
                flags.append('no readable items')
            pages.append((text,media,sorted(set(flags))))
    if not pages:
        raise ValueError('No slides in presentation order.')
    return pages

def source_text(pages):
    lines = ['# Extracted slide evidence','', 'Read text and media in the context of the original slides.','','']
    for i, (text,media,flags) in enumerate(pages,1):
        lines += [f'## S{i:02d}', '']
        lines += ['    ' + line for line in text] or ['    [no native text]']
        lines += ['']
        for name, data in media.items():
            lines.append(f'![S{i:02d} source image]({name})')
        lines += ['Review: '+s for s in flags]+['']
    return "\n".join(lines).rstrip("\n") + "\n"


def capture(pages, directory):
    for _, media, _ in pages:
        for name, data in media.items():
            with (directory / name).open('xb') as f:
                f.write(data)
    with (directory / 'source.md').open('x', encoding='utf-8') as f:
        f.write(source_text(pages))


def check_displays(lines, problems):
    """Check display boundaries only. No inference about the mathematics or its rendering."""
    start = None
    count = 0
    for i, line in enumerate(lines):
        if '$$' not in line:
            continue
        if line != '$$':
            problems.append(f'Line {i+1}: put each $$ delimiter on a line of its own')
            continue
        if start is None:
            if i and lines[i-1].strip():
                problems.append(f'Line {i+1}: leave a blank line before display math')
            start = i
        else:
            if not any(s.strip() for s in lines[start+1:i]):
                problems.append(f'Line {start+1}: empty display math')
            if i+1 < len(lines) and lines[i+1].strip():
                problems.append(f'Line {i+1}: leave a blank line after display math')
            count += 1
            start = None
    if start is not None:
        problems.append(f'Line {start+1}: unclosed display math')
    return count


def verify(pages, directory):
    """Check source identity, slide order and traceability. Interpretation requires a reader."""
    import csv
    notes = (directory / 'notes.md').read_text(encoding='utf-8')
    with (directory / 'coverage.csv').open(encoding='utf-8-sig',newline='') as f:
        rows = list(csv.DictReader(f))
    problems = []
    if (directory / 'source.md').read_text(encoding='utf-8').rstrip("\n") != source_text(pages).rstrip("\n"):
        problems.append('source.md differs from the slide text, table or image inventory')
    ids = [f'S{i:02d}' for i in range(1,len(pages)+1)]
    if [r.get('slide') for r in rows] != ids:
        problems.append('Require exactly one row per slide in presentation order: '+', '.join(ids))
    modules = ['一、本章目录','二、知识点详解','三、易混概念辨析','四、考点自查','五、公式速查']
    lines = notes.splitlines()
    if [l[3:].strip() for l in lines if l.startswith('## ')] != modules:
        problems.append('Use the five study-guide sections in order')
    if not re.match(r'^# [^\n]+\n\s*\n[A-Za-z0-9][^\n]*\n\s*\n## ', notes):
        problems.append('Place an English subtitle paragraph between the title and the contents')
    if '☐' not in notes.split('## 四、考点自查')[-1].split('## 五、公式速查')[0]:
        problems.append('Add a self-test checkbox')
    topics = set()
    for line in lines:
        m = re.match(r'^#{2,3} +(.+)$',line)
        if not m:
            continue
        topic = m[1].strip()
        if topic in topics or re.match(r'\[?S\d+\b|第\s*\d+\s*页',topic):
            problems.append('Use distinct concept headings instead of slide labels')
        topics.add(topic)
    media_names = {name for _,media,_ in pages for name in media}
    linked = re.findall(r'!\[[^\]]*\]\(([^)]*)\)',notes)
    for name in linked:
        if name not in media_names:
            problems.append('Link only original local slide pictures: '+name)
    if re.search(r'<(?:img|script|iframe|object)\b',notes,re.I):
        problems.append('Use plain Markdown with local images only')
    displays = check_displays(lines,problems)
    with (directory / 'outline.csv').open(encoding='utf-8-sig',newline='') as f:
        outline = list(csv.DictReader(f))
    by_page = {k:set() for k in ids}
    headings = []
    toc = notes.split('## 二、知识点详解')[0].split('## 一、本章目录')[-1].splitlines()
    cursor = 0
    for row in outline:
        if set(row) != {'id','chapter','topic','stars','slides','reason'} or not all(row.values()):
            raise ValueError('Invalid outline columns or blank field')
        key, topic, stars = row['id'], row['topic'], row['stars']
        if not re.fullmatch(r'\d+(?:\.\d+){1,3}', key) or not re.fullmatch('★{1,3}', stars):
            problems.append('Check topic ID and priority: '+key)
        heading = f'{key} {topic} {stars}'
        headings.append(heading)
        for sid in row['slides'].split():
            if sid not in by_page:
                problems.append('Unknown page '+sid)
            else:
                by_page[sid].add(heading)
        for i in range(cursor,len(toc)):
            cells = [x.strip().strip('*') for x in toc[i].strip().strip('|').split('|')]
            if cells == [key, row['chapter'], topic, stars, row['slides']]:
                cursor = i+1
                break
        else:
            problems.append('Missing or out-of-order contents row for '+key)
    if len({row['id'] for row in outline}) != len(outline):
        problems.append('Give each concept a unique number')
    body = notes.split('## 二、知识点详解')[-1].split('## 三、易混概念辨析')[0]
    if not headings or headings != re.findall(r'^### (.+)$',body,re.M):
        problems.append('Concept headings must match outline.csv in order, including stars')
    last = notes.split('## 五、公式速查')[-1]
    if '$$' not in last and '本节无公式' not in last:
        problems.append('Check the closing formula section')
    print(len(headings),'topics. Check reasoning, case interpretation and star assignments visually.')
    review = []
    for sid, (text,media,flags), r in zip(ids,pages,rows):
        issue = lambda msg: problems.append(sid+': '+msg)
        if set(r) != {'slide','section','images','evidence','status','open_issue'} or None in r.values():
            issue('invalid CSV columns or quoting')
            continue
        if r['section'] not in by_page[sid] or r['section'] not in topics:
            issue('section must match a topic in notes.md')
        if len(r['evidence'].strip())<3:
            issue('missing substantive evidence')
        if r['images'] != ('|'.join(media) or '-'):
            issue('image inventory differs from the slide')
        for name,data in media.items():
            pic = directory / name
            if not pic.is_file() or pic.is_symlink() or pic.read_bytes()!=data:
                issue('missing or changed image '+name)
        if r['status'] == 'review':
            review.append(sid)
            if r['open_issue'].strip() in ('','-'):
                issue('unresolved item must say what to confirm')
        elif r['status'] != 'checked' or r['open_issue'].strip()!='-':
            issue('use checked with a dash or review with a concrete question')
        if flags and r['status']!='review':
            issue('manual slide review needed: '+', '.join(flags))
    if problems:
        raise ValueError(chr(10).join(problems))
    print(f'{len(ids)} slides, {len(modules)} sections, {len(rows)} rows, {sum(len(m) for _,m,_ in pages)} raster images. Structure and image identity verified.')
    print(f'{displays} display blocks. Check equation coverage and visual alignment separately.')
    print('Open review:',', '.join(review) if review else 'none reported')
    print('Check meanings, formulas and calculations separately against the source.')


def original_extract(file, dest, pages):
    """Run the bundled local text extractor. Retain only images tied to the index."""
    import subprocess, sys, tempfile, importlib.util
    pdf = file.suffix.lower()=='.pdf'
    library = 'fitz' if pdf else 'pptx'
    script = 'extract_pdf.py' if pdf else 'extract_pptx.py'
    if importlib.util.find_spec(library) is None:
        log = f'{script} unavailable ({library} missing). Using local index only. Check visual coverage.'
        print(log)
    else:
        with tempfile.TemporaryDirectory(dir=dest) as temp:
            tmp = Path(temp)
            args = ['--outdir',temp,'--dpi','144'] if pdf else ['--images-dir',temp]
            result = subprocess.run([sys.executable, str(Path(__file__).with_name(script)),
                                    str(file.relative_to(Path.cwd())), *args],
                                    capture_output=True,encoding='utf-8',timeout=180)
            if result.returncode:
                raise ValueError(script+' failed. Verify local dependencies and input. '+result.stderr[-250:])
            log = script+' | '+file.name+'\n'+result.stdout.replace(temp,'[original media]')
            for i,(_, media, _) in enumerate(pages,1):
                paths = [tmp/f'page_{i:03d}.png'] if pdf else list(tmp.glob(f'p{i:03d}_img*'))
                for path in paths:
                    data = path.read_bytes()
                    name = next((key for key in media if media[key]==data),None)
                    if name is None and pdf and media:
                        import fitz
                        expected = next(iter(media))
                        if fitz.Pixmap(data).samples == fitz.Pixmap(media[expected]).samples:
                            name = expected
                    if name:
                        if data==media[name]:
                            media[name]=data
                        log = log.replace(path.name,name)
                    elif pdf:
                        log += '\nRenderer difference on page '+str(i)+'. Compare the indexed page visually against the PDF.\n'
                        print('Verify the indexed PDF page visually:',i)
                    else:
                        raise ValueError('Review differences between original export and page index: '+path.name)
            print('Processed with',script)
    (dest/'original-extract.txt').write_text(log, encoding='utf-8')


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','check'])
    parser.add_argument('folder',type=Path,help='inputs/<case>')
    parser.add_argument('destination',type=Path,nargs='?',help='check only, the output folder')
    args=parser.parse_args()
    base=Path.cwd().resolve()
    folder=args.folder.resolve()
    if folder.parent!=base/'inputs' or not folder.is_dir():
        raise ValueError('From the project root supply inputs/<case>.')
    decks=[p for p in folder.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in ('.pptx','.pdf')]
    if len(decks)!=1:
        raise ValueError('Use one local PPTX or PDF per input folder.')
    pages=read_deck(decks[0])
    home=base/'outputs'/folder.name
    if home.is_symlink() or home.resolve()!=home:
        raise ValueError('Use a local output folder with no links.')
    if args.action=='check':
        if not args.destination:
            raise ValueError('Supply the folder printed by prepare.')
        dest=args.destination.resolve()
        if dest!=home and dest.parent!=home:
            raise ValueError('Choose the matching local output folder.')
        verify(pages,dest)
        return
    if args.destination:
        raise ValueError('prepare selects a new output directory automatically.')
    home.mkdir(parents=True,exist_ok=True)
    dest=home
    if any(home.iterdir()):
        i=1
        while (home/f'repeat-{i:02d}').exists():
            i+=1
        dest=home/f'repeat-{i:02d}'
        dest.mkdir()
    original_extract(decks[0],dest,pages)
    capture(pages,dest)
    print('Output directory:',dest.relative_to(base))
    print('Slide count:',len(pages))
    for i,(text,media,flags) in enumerate(pages,1):
        print(f'S{i:02d}', len(text),'text segments',*media,*flags)

if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,KeyError,ET.ParseError,BadZipFile) as exc:
        raise SystemExit(str(exc))
