"""Every census model the element detail links to, checked against BioModels and PubMed.

For each [name, BioModels id, paper link] in the periodic table's element data (examples and candidates):
  - the BioModels entry opens (HTTP 200), and the BioModels API names the same paper the link points to;
  - a DOI or other paper link opens (HTTP 200). PubMed answers scripts and automated browsers with a bot check (HTTP
    203 or 403, a reCAPTCHA page; 2026-12-02), so a PubMed link is confirmed through NCBI's own API instead: E-utilities
    esummary must return the record, and its title is printed;
  - for a PubMed link, the paper's first author and year match the model's own name where the name starts with
    Author + year (BioModels' convention, e.g. "Cao2008 - Network of a toggle switch"); a year one off (epub against
    print) is noted, not failed.
Prints one line per model; exit 1 on any mismatch or dead link.

Run: python3 tools/check_model_links.py [PAGE]   (default every-line-is-a-loop.html beside tools/; needs the network)
"""

from __future__ import annotations

import json
import pathlib
import re
import sys
import time
import unicodedata
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'every-line-is-a-loop.html'
UA = {'User-Agent': 'Mozilla/5.0 (link check)'}


def get(url: str, accept: str = '*/*') -> tuple[int, str]:
    """(status, body) for a GET, following redirects; status 0 on a network error."""
    req = urllib.request.Request(url, headers=dict(UA, Accept=accept))
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, ''
    except Exception as e:  # noqa: BLE001  any network failure is a failed link
        return 0, str(e)


def elements(page: pathlib.Path) -> list[dict]:
    """The periodic table's element data (the E array in its script)."""
    s = page.read_text(encoding='utf-8')
    i = s.index("var E = ", s.index('id="ptable"')) + 8
    depth = 0
    for j in range(i, len(s)):
        if s[j] == '[':
            depth += 1
        elif s[j] == ']':
            depth -= 1
            if not depth:
                return json.loads(s[i : j + 1])
    raise ValueError('no element data')


def plain(x: str) -> str:
    """Lower case without accents, for comparing surnames."""
    return unicodedata.normalize('NFKD', x).encode('ascii', 'ignore').decode().lower()


def main() -> int:
    seen, fails = {}, []
    for e in elements(PAGE):
        for key in ('examples', 'candidates'):
            for name, mid, paper in e.get(key) or []:
                seen.setdefault(mid, (name, paper, []))[2].append(f'{e["num"]} {key}')
    for mid, (name, paper, where) in sorted(seen.items()):
        bad = []
        st, body = get(f'https://www.ebi.ac.uk/biomodels/{mid}?format=json', 'application/json')
        api = json.loads(body) if st == 200 else {}
        pub = (api.get('publication') or {})
        link = pub.get('link') or ''
        if st != 200:
            bad.append(f'BioModels API {st}')
        page_st, _ = get(f'https://www.ebi.ac.uk/biomodels/{mid}')
        if page_st != 200:
            bad.append(f'BioModels page {page_st}')
        if not paper:
            bad.append('no paper link')
        else:
            pid = paper.rstrip('/').rsplit('/', 1)[1] if 'pubmed' in paper else paper.split('doi.org/', 1)[-1]
            if pid.lower() not in link.lower():
                bad.append(f'paper {pid} is not BioModels\' {link or "(none)"}')
            if 'pubmed' not in paper:
                pst, _ = get(paper, 'text/html')
                if pst != 200:
                    bad.append(f'paper link {pst}')
        title = ''
        if 'pubmed' in paper:
            pmid = paper.rstrip('/').rsplit('/', 1)[1]
            time.sleep(0.4)  # NCBI asks for at most three requests a second without a key
            st2, body2 = get(f'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id={pmid}&retmode=json')
            rec = json.loads(body2).get('result', {}).get(pmid, {}) if st2 == 200 else {}
            title = rec.get('title', '')
            first = plain(''.join((rec.get('authors') or [{}])[0].get('name', '').split(' ')[:-1]))   # 'de Vries G' -> devries
            year = (rec.get('pubdate') or '')[:4]
            m = re.match(r'([A-Za-zÀ-ſ]+?)(\d{4})', api.get('name') or name)
            if not rec:
                bad.append('PubMed esummary empty')
            elif m and plain(m.group(1)) != first:
                bad.append(f'name {m.group(1)}{m.group(2)} vs paper {first} {year}')
            elif m and year.isdigit() and abs(int(m.group(2)) - int(year)) == 1:
                title += f'  (named {m.group(2)}, paper dated {year})'
            elif m and m.group(2) != year:
                bad.append(f'name {m.group(1)}{m.group(2)} vs paper {first} {year}')
        mark = 'ok  ' if not bad else 'FAIL'
        print(f'{mark} {mid} {name[:40]:40} {paper:45} {title[:70]}' + ('' if not bad else '  <- ' + '; '.join(bad)))
        if bad:
            fails.append(mid)
    print(f'{len(seen)} models, {len(fails)} failing')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
