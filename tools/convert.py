#!/usr/bin/env python3
"""hwpx -> Quarto(.qmd) 변환기.  사용법: python3 tools/convert.py files/원본.hwpx
   병합된 표는 표로 만들지 않고, 병합된 칸의 값을 행마다 반복해 한 행씩 풀어 쓴다.
   주의: 실행하면 01~05, a01~a11 qmd 파일을 새로 쓴다(손으로 고친 내용은 사라짐)."""
import re, sys, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
q = lambda e: e.tag.split('}')[-1]
EQ = {
 '①총': r'\text{교과 점수} = \left(1 - \frac{\text{② 최하위 성취도 과목수}}{\text{① 총 이수 과목수}}\right) \times 80',
 '최하위': r'\text{교과 점수} = \left(1 - \frac{\text{최하위 성취도 과목수}}{\text{총 이수 과목수}}\right) \times 80',
 '조정': r'\text{조정 결석일수} = \text{실제 결석일수} \times \frac{3}{Y}',
 '60점': r'\text{중학교 성적 환산 점수} = \left(1 - \frac{\text{60점 미만 과목수}}{\text{총 응시 과목수}}\right) \times 100',
 '출결': r'\text{출결 점수} = 20 - (\text{결석일수} \times 0.2)',
}

def esc(s):
    s = re.sub(r'([\\`*_\[\]<>$#|~^])', r'\\\1', s)
    s = re.sub(r'^(\(?\d+)([.)])(?=\s)', r'\1\\\2', s)          # 자동 번호목록 방지
    s = re.sub(r'^([-+:])(?=\s)', r'\\\1', s)
    return s

def ptext(p):
    out = []
    for r in p:
        if q(r) != 'run': continue
        for t in r:
            if q(t) == 't':
                out.append(t.text or '')
                for x in t:
                    out.append({'tab': ' ', 'fwSpace': ' ', 'nbSpace': ' ', 'lineBreak': '\n'}.get(q(x), ''))
                    out.append(x.tail or '')
    s = ''.join(out).replace('\U000f03c5', '■').replace('·\n', '·')
    return '\n'.join(re.sub(r'\s+', ' ', l).strip() for l in s.split('\n')).strip()

# ---------- 블록 모델: ('p',text) ('eq',latex) ('fn',text) ('mark',text) ('tbl',Table)
class Table:
    def __init__(s, el):
        s.cells = []
        for tr in el:
            if q(tr) != 'tr': continue
            for tc in tr:
                if q(tc) != 'tc': continue
                a = next(x for x in tc if q(x) == 'cellAddr'); sp = next(x for x in tc if q(x) == 'cellSpan')
                c = dict(r=int(a.get('rowAddr')), c=int(a.get('colAddr')), rs=int(sp.get('rowSpan')), cs=int(sp.get('colSpan')))
                c['b'] = [b for l in tc if q(l) == 'subList' for b in blocks(l)]
                s.cells.append(c)
        s.nr = int(el.get('rowCnt')); s.nc = int(el.get('colCnt'))
        s.full = [c for c in s.cells if c['b']]
        s.grid = {(i, j): c for c in s.cells for i in range(c['r'], c['r']+c['rs']) for j in range(c['c'], c['c']+c['cs'])}
        s.merged = any(c['rs'] > 1 or c['cs'] > 1 for c in s.cells)

def blocks(node):
    out = []
    for p in node:
        if q(p) != 'p': continue
        t = ptext(p)
        if t: out.append(('p', t))
        for r in p:
            if q(r) != 'run': continue
            for o in r:
                k = q(o)
                if k == 'tbl': out.append(('tbl', Table(o)))
                elif k == 'equation':
                    s = ''.join(x.text or '' for x in o.iter() if q(x) == 'script')
                    out.append(('eq', next(v for key, v in EQ.items() if key in s)))
                elif k == 'ctrl':
                    for x in o:
                        if q(x) == 'footNote':
                            out.append(('fn', re.sub(r'\s+', ' ', ''.join(ptext(y) for y in x.iter() if q(y) == 'p')).strip()))
                elif k in ('container', 'rect'):
                    inner = [b for x in o.iter() if q(x) == 'drawText' for y in x if q(y) == 'subList' for b in blocks(y)]
                    if inner: out.append(('mark' if k == 'container' else 'box', inner))
    return out

def plain(bs, sep=' '):
    ls = [l for k, v in bs if k == 'p' for l in v.split('\n')]
    if len(ls) > 1 and all(len(l) <= 1 for l in ls): sep = ''    # 세로쓰기
    s = sep.join(ls)
    return s if len(s) > 12 else re.sub(r'(?<=^[가-힣]) +(?=[가-힣]( |$))|(?<= [가-힣]) +(?=[가-힣]( |$))', '', s)

def box(title, body, cls='box'):
    o = ['', f'::: {{.{cls}}}', '']
    if title: o += [f'**{esc(title)}**', '']
    return o + body + ['', ':::', '']

def cell_lines(bs):
    return [l for k, v in bs if k == 'p' for l in v.split('\n')]

def item(key, bs):
    ls = cell_lines(bs)
    if not ls: return []
    k = f'**{esc(key)}**: ' if key else ''
    if len(ls) == 1: return [f'- {k}{esc(ls[0])}']
    bullet = [i for i, l in enumerate(ls) if re.match(r'[•⦁▪·]', l)]
    if not bullet: return [f'- {k}' + ' '.join(esc(l) for l in ls)]
    return [f'- {k}' + ' '.join(map(esc, ls[:bullet[0]])), ''] + [
        '    - ' + ' '.join(map(esc, [re.sub(r'^[•⦁▪·]\s*', '', ls[i])] + ls[i+1:j]))
        for i, j in zip(bullet, bullet[1:] + [len(ls)])]

def uniq(cs):
    out = []
    for c in cs:
        if c and c['b'] and c not in out: out.append(c)
    return out

def records(t):
    """병합 표 -> 한 행씩"""
    head = max(c['rs'] for c in t.cells if c['r'] == 0)
    if head < t.nr and plain(t.grid[head, 0]['b']) == '평가요소': head += 1   # 항목 이름이 한 줄 더 있는 표
    first = t.grid[0, 0]
    lab = first['cs']
    title0 = plain(t.grid[0, lab]['b']) if (0, lab) in t.grid else ''
    if title0 == '학교계열': lab += t.grid[0, lab]['cs']
    hdr = lambda j: ' › '.join(x for x in (plain(c['b']) for c in uniq(t.grid.get((i, j)) for i in range(head))) if x != '-')
    if t.nr == head or not any(c['r'] >= head for c in t.full):   # 빈 서식: 항목 이름만
        return [''] + [f'- {esc(hdr(j))}' for j in range(t.nc)] + ['']
    out = ['', '::: {.records}', '']
    for i in range(head, t.nr):
        row = uniq(t.grid.get((i, j)) for j in range(t.nc))
        if not row: continue
        labels = [c for c in row if c['c'] < lab and c['c'] + c['cs'] <= lab]
        vals = [c for c in row if c not in labels]
        spill = [c for c in vals if c['c'] < lab]
        out += ['**' + ' › '.join(esc(plain(c['b'])) for c in labels) + '**', '']
        for c in vals:
            if c in spill:
                for l in cell_lines(c['b']): out += [esc(l), '']
                continue
            keys = []
            for j in range(c['c'], c['c'] + c['cs']):
                if hdr(j) not in keys: keys.append(hdr(j))
            out += item('·'.join(keys), c['b'])
        out.append('')
    return out + [':::', '']

def pipe(rows, wide=False):
    f = lambda c: '<br>'.join(map(esc, c)) or ' '
    n = len(rows[0])
    o = ['', '::: {.%s}' % ('tbl .wide' if wide else 'tbl'), '']
    o += ['| ' + ' | '.join(f(c) for c in rows[0]) + ' |', '|' + (':--:' if wide else ':---').join(['']+['|']*(n-1)+['|'])]
    o += ['| ' + ' | '.join(f(c) for c in r) + ' |' for r in rows[1:]]
    return o + ['', ':::', '']

def table(t):
    f = t.full
    if not f: return []
    txt = [plain(c['b']) for c in f]
    if txt[0] == '고입전형 총점':
        return box('', ['고입전형 총점(100점) = 교과 점수(80점) + 출결 점수(20점)'])
    arrows = [c for c in f if plain(c['b']) in ('➜', '→')]
    if arrows:                                   # 흐름도 -> 순서대로
        cols = sorted({c['c'] for c in f if c not in arrows})
        labeled = plain(f[0]['b']) == '절차'
        out = ['', '::: {.steps}', '']; n = 0
        for j in cols[1:] if labeled else cols:
            cs = [c for c in f if c['c'] == j and c not in arrows]; n += 1
            if cs[0]['b'][0][0] == 'box':
                ls = [l for b in cs[0]['b'] for l in cell_lines(b[1])]
                out.append(f'- **{esc(ls[0])}** ' + ' '.join(map(esc, ls[1:])))
            else:
                out.append(f'- **{n}단계 {esc(plain(cs[0]["b"]))}**' + (f' (주체: {esc(plain(cs[1]["b"]))})' if labeled else ''))
                if not labeled: out += [''] + ['    - ' + esc(l.lstrip('▪')) for l in cell_lines(cs[1]['b'])]
        return out + ['', ':::', '']
    nested = any(k == 'tbl' for c in f for k, _ in c['b'])
    if len(f) == 1: return box('', body(f[0]['b'], True))
    if len(f) == 2 and t.nc in (1, 3) and not (t.nc == 3 and t.nr == 1):
        return box(' '.join(cell_lines(f[0]['b'])), body(f[1]['b'], True))
    if nested or (t.nc == 3 and t.nr == 3 and t.merged and txt[0] != '구분' and len(f) < 5 and '검정고시' not in txt[0]):
        return box('', [l for c in f for l in body(c['b'], True)], 'form')
    if t.merged:
        h = [plain(t.grid[0, j]['b']) for j in range(t.nc)]
        for p in range(2, t.nc):                  # '구분|소속 지역'이 옆으로 반복되는 표
            if t.nc % p == 0 and all(h[j] == h[j % p] for j in range(t.nc)):
                rows, notes = [[[x] for x in h[:p]]], []
                for k in range(0, t.nc, p):
                    for i in range(1, t.nr):
                        cs = uniq(t.grid.get((i, k+d)) for d in range(p))
                        if len(cs) == p: rows.append([cell_lines(c['b']) for c in cs])
                        elif cs: notes.append(plain(cs[0]['b']))
                return pipe(rows) + [esc(n) for n in notes] + ['']
        return records(t)
    return pipe([[cell_lines(t.grid[i, j]['b']) for j in range(t.nc)] for i in range(t.nr)], t.nc > 10)

HEAD = re.compile(r'^([가-하])\. ')
def is_head(l):
    return bool(HEAD.match(l)) and len(l) <= 45 and not re.search(r'(함|음|다\.?|[자부])$|: .{12,}', l)

def body(bs, inbox=False):
    out = []
    for k, v in bs:
        if k == 'p':
            for l in v.split('\n'):
                if not inbox and re.match(r'^\d+\. ', l): out += ['## ' + esc(l), '']
                elif not inbox and re.match(r'^(▣|■|\[참고\] |<서식>|<예시> |<별표)', l): out += ['### ' + esc(l), '']
                elif not inbox and is_head(l): out += ['### ' + esc(l), '']
                else: out += [esc(l), '']
        elif k == 'eq': out += ['$$', v, '$$', '']
        elif k == 'fn': out += ['※ 각주: ' + esc(v), '']
        elif k in ('box',): out += box('', body(v, True))
        elif k == 'tbl':
            f = v.full
            if not inbox and v.nr == 1 and v.nc == 3 and len(f) == 2:      # 소제목 띠
                n, t = plain(f[0]['b']), ' '.join(cell_lines(f[1]['b']))
                out += [f'## {n}. {esc(t)}' if n.isdigit() else f'## [{n}] {esc(t)}'.replace('[', r'\[').replace(']', r'\]'), '']
            else: out += table(v)
    return out

CH = [('01-overview', 2), ('02-early', 3), ('03-late', 4), ('04-special', 5), ('05-admin', 6)]

def write(name, title, lines, extra=''):
    s = '\n'.join(lines); s = re.sub(r'\n{3,}', '\n\n', s).strip()
    (ROOT / f'{name}.qmd').write_text(f'# {title}\n\n{extra}{s}\n', encoding='utf-8')

def main(path):
    z = zipfile.ZipFile(path)
    sec = lambda i: blocks(ET.fromstring(z.read(f'Contents/section{i}.xml')))
    for name, i in CH:
        bs = sec(i)
        k = next(n for n, (t, v) in enumerate(bs) if t == 'tbl' and v.nr == 1 and v.nc == 3)
        num, tit = [plain(c['b']) for c in bs[k][1].full]
        write(name, f'{num}. {tit}', body(bs[k+1:]))
    parts, cur = [], None
    for b in sec(7):
        if b[0] == 'mark': cur = []; parts.append((plain(b[1]), cur))
        else: cur.append(b)
    for n, (lab, bs) in enumerate(parts, 1):
        assert lab == f'붙임 {n}', lab
        tit = plain(bs[0][1].full[0]['b']); bs = bs[1:]
        dept = ''
        if bs[0][0] == 'p' and re.fullmatch(r'\S+과', bs[0][1]): dept = f'담당 부서: {bs[0][1]}\n\n'; bs = bs[1:]
        if n == 11: bs = bs[:-1]                 # 뒤표지(문의처)는 첫 화면에 따로 실음
        write(f'a{n:02d}', f'붙임 {n}. {tit}', body(bs), dept)

if __name__ == '__main__': main(sys.argv[1])
