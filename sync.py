import json, os, datetime, unicodedata, re, requests, pronotepy
from base64 import b64encode
from nacl import encoding, public
from zoneinfo import ZoneInfo

creds = json.loads(os.environ["PRONOTE_CREDS"])
c = pronotepy.Client.token_login(creds["pronote_url"], creds["username"], creds["password"], creds["uuid"])
new_creds = json.dumps(c.export_credentials())

repo = os.environ["GITHUB_REPOSITORY"]
api_base = f"https://api.github.com/repos/{repo}"
headers = {"Authorization": f"Bearer {os.environ['GH_PAT']}", "Accept": "application/vnd.github+json"}
pub = requests.get(f"{api_base}/actions/secrets/public-key", headers=headers).json()
pk = public.PublicKey(pub["key"].encode("utf-8"), encoding.Base64Encoder())
encrypted = b64encode(public.SealedBox(pk).encrypt(new_creds.encode("utf-8"))).decode("utf-8")
requests.put(f"{api_base}/actions/secrets/PRONOTE_CREDS", headers=headers, json={"encrypted_value": encrypted, "key_id": pub["key_id"]})

today = datetime.date.today()
lessons = c.lessons(today - datetime.timedelta(days=2), today + datetime.timedelta(days=30))

paris = ZoneInfo("Europe/Paris")
utc = ZoneInfo("UTC")

def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "autre"

by_subject = {}
for i, l in enumerate(lessons):
    if l.canceled:
        continue
    subj = l.subject.name if l.subject else "Cours"
    room = (l.classroom or "").replace(",", "\\,")
    prof = (l.teacher_name or "").replace(",", "\\,")
    s_utc = l.start.replace(tzinfo=paris).astimezone(utc).strftime("%Y%m%dT%H%M%SZ")
    e_utc = l.end.replace(tzinfo=paris).astimezone(utc).strftime("%Y%m%dT%H%M%SZ")
    clean_uid = "".join(ch for ch in str(l.id) if ch.isalnum()) + f"-{i}@pronote"
    event = [
        "BEGIN:VEVENT",
        f"UID:{clean_uid}",
        f"DTSTAMP:{datetime.datetime.now(utc).strftime('%Y%m%dT%H%M%SZ')}",
        f"DTSTART:{s_utc}",
        f"DTEND:{e_utc}",
        f"SUMMARY:{subj.replace(',', '\\,')}",
        f"LOCATION:{room}",
        f"DESCRIPTION:Prof : {prof}",
        "END:VEVENT"
    ]
    by_subject.setdefault(subj, []).extend(event)

os.makedirs("matieres", exist_ok=True)
for f in os.listdir("matieres"):
    if f.endswith(".ics"):
        os.remove(os.path.join("matieres", f))

for subj, events in by_subject.items():
    fname = f"matieres/{slugify(subj)}.ics"
    cal = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Pronote Sync//FR", f"X-WR-CALNAME:{subj}", "X-WR-TIMEZONE:Europe/Paris"] + events + ["END:VCALENDAR"]
    with open(fname, "w", encoding="utf-8") as f:
        f.write("\n".join(cal))

