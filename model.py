"""PawBit Creator project format and Pawbit pack exporter."""
import json
import re
from pathlib import Path

VERSION = 1
WIDTH, HEIGHT = 36, 28
INKS = ".BSLHEA"
KINDS = ("skin", "hat", "theme")
ID = re.compile(r"[a-z0-9._-]{1,48}\Z")
COLOR = re.compile(r"#[0-9a-fA-F]{6}\Z")

def template(kind):
    if kind == "theme":
        return []
    path = Path(__file__).parent / "templates" / (kind + ".txt")
    return [s.strip().splitlines() for s in path.read_text(encoding="utf-8").split("---")]

def item(kind="skin", number=1):
    return {"kind":kind, "id":f"custom.{kind}{number}", "name":f"{kind.title()} {number}",
            "base":"#8976c3", "accent":"#f1aac5", "pattern":0, "frames":template(kind)}

def project():
    return {"format":"pawbit-project", "version":VERSION, "name":"My collection", "items":[item()]}

def validate(p):
    if p.get("format") != "pawbit-project" or p.get("version") != VERSION:
        raise ValueError("Unsupported project format or version.")
    if not isinstance(p.get("name"), str) or not p["name"].strip():
        raise ValueError("Collection name is required.")
    items=p.get("items")
    if not isinstance(items,list) or not 1<=len(items)<=512:
        raise ValueError("A collection must contain 1–512 items.")
    ids=set()
    for i in items:
        if i.get("kind") not in KINDS: raise ValueError("Unknown item kind.")
        if not isinstance(i.get("id"),str) or not ID.fullmatch(i["id"]): raise ValueError("Invalid item ID.")
        if i["id"] in ids: raise ValueError("Duplicate ID: "+i["id"])
        ids.add(i["id"])
        if not isinstance(i.get("name"),str) or not 1<=len(i["name"])<=24 or "|" in i["name"] or any(ord(c)<32 for c in i["name"]):
            raise ValueError("Item names must contain 1–24 characters without |.")
        if not all(isinstance(i.get(k),str) and COLOR.fullmatch(i[k]) for k in ("base","accent")):
            raise ValueError("Colors must be #RRGGBB.")
        limit=16 if i["kind"]=="hat" else 4
        if type(i.get("pattern")) is not int or not 0<=i["pattern"]<limit:
            raise ValueError("Invalid pattern.")
        frames=i.get("frames")
        if not isinstance(frames,list): raise ValueError("Frames must be a list.")
        if i["kind"]=="theme":
            if frames: raise ValueError("Themes do not contain frames.")
        elif len(frames) not in (1,8):
            raise ValueError("Sprites must have 1 or 8 frames.")
        for frame in frames:
            if not isinstance(frame,list) or len(frame)!=HEIGHT or any(
                not isinstance(row,str) or len(row)!=WIDTH or any(c not in INKS for c in row) for row in frame):
                raise ValueError("Each frame must be 36 × 28 using . B S L H E A.")
    return p

def load(path):
    return validate(json.loads(Path(path).read_text(encoding="utf-8")))

def save(p,path):
    validate(p)
    Path(path).write_text(json.dumps(p,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def export(p,folder):
    validate(p)
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
    lines=["# PawBit Creator · data pack"]
    for index,i in enumerate(p["items"]):
        fields=[i["kind"],i["id"],i["name"],i["base"],i["accent"]]
        if i["kind"]!="theme":
            sprite=f"sprite-{index}.txt"
            fields.extend((str(i["pattern"]),sprite))
            (folder/sprite).write_text("\n---\n".join("\n".join(f) for f in i["frames"])+"\n",encoding="utf-8")
        lines.append("|".join(fields))
    (folder/"pack.txt").write_text("\n".join(lines)+"\n",encoding="utf-8")

