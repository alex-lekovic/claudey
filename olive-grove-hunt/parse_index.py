#!/usr/bin/env python3
"""Parse the Producer Index (2024, 2025 books) into name/location/website records,
then flag coastal candidates by town-name matching."""
import re, json, pathlib

TXT = pathlib.Path(__file__).parent / "pdf_text"

# Coastal town keywords (lowercase) — towns within ~10km of open coast across AU.
COASTAL_TOWNS = {
 # SA Fleurieu / coast
 "myponga","sellicks","aldinga","normanville","victor harbor","port elliot","goolwa",
 "middleton","second valley","cape jervis","yankalilla","carrickalinga","port willunga",
 "moana","maslin","christies","brighton","glenelg","goolwa","hindmarsh island","encounter bay",
 # SA other coast
 "robe","beachport","kingston","port macdonnell","cape jaffa","mount benson","wangolina",
 "port lincoln","coffin bay","tumby bay","streaky bay","port neill","arno bay","kadina","wallaroo","moonta",
 "nepean bay","kingscote","penneshaw","american river","emu bay","stansbury","edithburgh",
 # VIC Mornington / Bellarine / Surf Coast / Gippsland coast
 "portsea","sorrento","blairgowrie","rye","boneo","cape schanck","flinders","shoreham","merricks",
 "balnarring","somers","point leo","st andrews beach","fingal","red hill","main ridge","dromana","rosebud",
 "drysdale","portarlington","ocean grove","barwon heads","queenscliff","point lonsdale","st leonards","indented head",
 "wallington","curlewis","clifton springs","torquay","anglesea","aireys inlet","lorne","apollo bay","port fairy",
 "portland","warrnambool","phillip island","san remo","cowes","ventnor","inverloch","cape paterson","venus bay",
 "waratah bay","corinella","metung","lakes entrance","paynesville","fish creek","walkerville",
 # TAS coast
 "south arm","sandford","cremorne","clifton beach","dodges ferry","primrose sands","opossum bay","lauderdale",
 "swansea","orford","triabunna","bicheno","coles bay","apslawn","cranbrook","dolphin sands","freycinet",
 "bruny","dennes point","adventure bay","ulverstone","penguin","burnie","devonport","port sorell","latrobe",
 "st helens","binalong bay","scamander","stanley","smithton","killiecrankie","whitemark","flinders island",
 # WA coast
 "yallingup","dunsborough","busselton","cowaramup","gracetown","margaret river","prevelly","augusta","karridale",
 "eagle bay","naturaliste","quindalup","vasse","wilyabrup","capel","myalup","binningup","preston beach",
 "denmark","albany","torbay","youngs siding","bremer bay","esperance","myrup","lancelin","karakin",
 "geraldton","drummond cove","dongara","jurien","cervantes","guilderton","yanchep","two rocks","mandurah","dawesville",
 # NSW coast
 "kiama","gerringong","berry","shoalhaven","nowra","jervis bay","huskisson","vincentia","falls creek",
 "ulladulla","milton","bawley point","mollymook","moruya","narooma","tilba","bermagui","tanja","tathra",
 "kalaru","merimbula","pambula","eden","bega","byron bay","ewingsdale","ballina","lennox","kingscliff",
 "port macquarie","coffs harbour","forster","tuncurry","nambucca","yamba","carool","terrigal","forresters beach",
 # QLD coast (rare)
 "noosa","bundaberg","yeppoon","agnes water",
}

def parse_index(fname, start_marker="Producer Index"):
    txt = (TXT / fname).read_text()
    # locate the LAST occurrence of the index header (TOC has an earlier one)
    idx = txt.rfind(start_marker)
    if idx == -1:
        return []
    body = txt[idx:]
    lines = [l.rstrip() for l in body.splitlines()]
    entries = []
    cur_name = []
    cur = None
    def flush():
        nonlocal cur, cur_name
        if cur and cur.get("name"):
            entries.append(cur)
        cur = None
        cur_name = []
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        if s.startswith("Products:"):
            # name is what we accumulated
            name = " ".join(cur_name).strip()
            name = re.sub(r"\s+", " ", name)
            cur = {"name": name, "location": "", "website": ""}
            cur_name = []
            continue
        if cur is None:
            # accumulating a name (skip page numbers / stray headers)
            if s in ("Producer Index",) or s.isdigit():
                continue
            cur_name.append(s)
            continue
        # inside an entry
        m = re.match(r"Location:\s*(.+)", s)
        if m:
            cur["location"] = m.group(1).strip()
            continue
        um = re.search(r"(https?://\S+|www\.\S+)", s)
        if um and not cur["website"]:
            cur["website"] = um.group(1).strip().rstrip(".,")
            # a URL typically ends an entry
            flush()
            continue
        # lines like E:, M:, Other outlets:, Farmgate:, blurbs — ignore for name,
        # but if we already have location+something and hit a plain name-ish line, it may be next entry with no URL
    flush()
    return entries

def is_coastal(loc):
    l = loc.lower()
    return [t for t in COASTAL_TOWNS if t in l]

for fn, yr in [("aioa2024.txt","2024"), ("aioa2025.txt","2025")]:
    ents = parse_index(fn)
    coastal = [(e, is_coastal(e["location"])) for e in ents]
    coastal = [(e, hits) for e, hits in coastal if hits]
    print(f"\n===== {yr}: {len(ents)} producers in index, {len(coastal)} coastal-town matches =====")
    for e, hits in sorted(coastal, key=lambda x: x[0]["location"]):
        print(f"  {e['name']}  |  {e['location']}  |  {e['website']}   [{','.join(hits)}]")
    # dump full index for reference
    (TXT.parent / f"index_{yr}.json").write_text(json.dumps(ents, indent=1))
