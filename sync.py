import json, os, datetime, requests, pronotepy
from base64 import b64encode
from nacl import encoding, public

creds = json.loads(os.environ["PRONOTE_CREDS"])
c = pronotepy.Client.token_login(creds["pronote_url"], creds["username"], creds["password"], creds["uuid"])
new_creds = json.dumps(c.export_credentials())

repo = os.environ["GITHUB_REPOSITORY"]
headers = {"Authorization": f"Bearer {os.environ['GH_PAT']}", "Accept": "application/vnd.github+json"}
pub = requests.get(f"https://api.github.com/repos/{repo}/actions/secrets/public-key", headers=headers).json()
pk = public.PublicKey(pub["key"].encode("utf-8"), encoding.Base64Encoder())
encrypted = b64encode(public.SealedBox(pk).encrypt(new_creds.encode("utf-8"))).decode("utf-8")
requests.put(f"https://api.github.com/repos/{repo}/actions/secrets/PRONOTE_CREDS", headers=headers, json={"encrypted_value": encrypted, "key_id": pub["key_id"]})

today = datetime.date.today()
lessons = c.lessons(today - datetime.timedelta(days=2), today + datetime.timedelta(days=30))

from zoneinfo import ZoneInfo
paris = ZoneInfo("Europe/Paris")
utc = ZoneInfo("UTC")

lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Pronote Sync//FR", "X-WR-CALNAME:Pronote", "X-WR-TIMEZONE:Europe/Paris"]
for i, l in enumerate(lessons):
    if l.canceled:
        continue
    subj = (l.subject.name if l.subject else "Cours").replace(",", "\\,")
    room = (l.classroom or "").replace(",", "\\,")
    prof = (l.teacher_name or "").replace(",", "\\,")
    s_utc = l.start.replace(tzinfo=paris).astimezone(utc).strftime("%Y%m%dT%H%M%SZ")
    e_utc = l.end.replace(tzinfo=paris).astimezone(utc).strftime("%Y%m%dT%H%M%SZ")
    clean_uid = "".join(ch for ch in str(l.id) if ch.isalnum()) + f"-{i}@pronote"
    lines.extend([
        "BEGIN:VEVENT",
        f"UID:{clean_uid}",
        f"DTSTAMP:{datetime.datetime.now(utc).strftime('%Y%m%dT%H%M%SZ')}",
        f"DTSTART:{s_utc}",
        f"DTEND:{e_utc}",
        f"SUMMARY:{subj}",
        f"LOCATION:{room}",
        f"DESCRIPTION:Prof : {prof}",
        "END:VEVENT"
    ])
lines.append("END:VCALENDAR")

with open("pronote.ics", "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
