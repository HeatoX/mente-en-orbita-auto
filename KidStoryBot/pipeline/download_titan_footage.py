import urllib.parse
import urllib.request
import json
import ssl
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

headers = {'Authorization': config.PEXELS_API_KEY, 'User-Agent': 'KidStoryBot/2.0'}
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

out_dir = r"C:\Users\PABLO\Desktop\CANALYOUTUBE\KidStoryBot\output\2026-10-18_SHORT_motivacion_titan_disciplina_militar\scenes"
os.makedirs(out_dir, exist_ok=True)

queries = [
    ('scene_01.mp4', 'winter running snow road dark back view'),
    ('scene_02.mp4', 'man pushups ground training outdoor dark'),
    ('scene_03.mp4', 'man running dark cold morning road'),
    ('scene_04.mp4', 'man doing pushups wet road dark rain')
]

for filename, q in queries:
    target = os.path.join(out_dir, filename)
    if os.path.exists(target) and os.path.getsize(target) > 500000:
        print(f"Already downloaded: {filename}")
        continue
    params = urllib.parse.urlencode({'query': q, 'per_page': 10, 'orientation': 'portrait'})
    url = f"https://api.pexels.com/videos/search?{params}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=12, context=ctx) as r:
            data = json.loads(r.read().decode('utf-8'))
        videos = data.get('videos', [])
        if not videos:
            fallback_q = q.split()[0] + " " + q.split()[1] + " dark"
            params = urllib.parse.urlencode({'query': fallback_q, 'per_page': 10, 'orientation': 'portrait'})
            req = urllib.request.Request(f"https://api.pexels.com/videos/search?{params}", headers=headers)
            with urllib.request.urlopen(req, timeout=12, context=ctx) as r:
                videos = json.loads(r.read().decode('utf-8')).get('videos', [])
        
        found = False
        for v in videos:
            v_files = [f for f in v.get('video_files', []) if f.get('file_type') == 'video/mp4' and f.get('link')]
            hd = [f for f in v_files if f.get('width', 0) >= 720 and f.get('height', 0) >= 720]
            pool = hd if hd else v_files
            if pool:
                best = sorted(pool, key=lambda x: abs((x.get('width') or 1080) - 1080))[0]
                print(f"Downloading {filename} for query '{q}': ID {v['id']}")
                video_req = urllib.request.Request(best['link'], headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(video_req, context=ctx, timeout=30) as resp, open(target, 'wb') as f_out:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        f_out.write(chunk)
                print(f"✓ Saved {filename} ({os.path.getsize(target)} bytes)")
                found = True
                break
        if not found:
            print(f"No video found for {q}")
    except Exception as e:
        print(f"Error searching {q}: {e}")
