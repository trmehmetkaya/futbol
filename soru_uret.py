import os
import re
import time
import json
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()

KATEGORILER = [
    {"id": "super_lig", "ad": "Süper Lig", "odak": "Türkiye Süper Ligi güncel sezon maçları, yıldız futbolcular, teknik direktörler, stadyumlar ve derbi tarihi"},
    {"id": "premier_lig", "ad": "İngiltere Premier Lig", "odak": "İngiltere Premier Lig kulüpleri, güncel yıldızlar, rekor transferler ve efsane isimler"},
    {"id": "la_liga", "ad": "İspanya LaLiga", "odak": "İspanya LaLiga devleri, El Clasico yıldızları, güncel kadrolar ve teknik direktörler"},
    {"id": "serie_a", "ad": "İtalya Serie A", "odak": "İtalya Serie A takımları, efsane oyuncular ve güncel yıldızlar"},
    {"id": "bundesliga", "ad": "Almanya Bundesliga", "odak": "Almanya Bundesliga kulüpleri, gol kralları ve güncel yıldız futbolcular"},
    {"id": "ligue_1", "ad": "Fransa Ligue 1", "odak": "Fransa Ligue 1 takımları, yetişen yıldızlar ve güncel kadrolar"},
    {"id": "avrupa_kupalari", "ad": "Avrupa Geceleri", "odak": "Şampiyonlar Ligi, Avrupa Ligi ve Konferans Ligi finalleri, gol kralları ve güncel maçlar"},
    {"id": "milli_turnuvalar", "ad": "Dünya & Uluslar Kupası", "odak": "Dünya Kupası, Avrupa Şampiyonası ve UEFA Uluslar Ligi tarihi ile A Milli Takım yıldızları"}
]

HARFLER = ["A", "B", "C", "Ç", "D", "E", "F", "G", "H", "İ", "K", "L", "M", "N", "O", "Ö", "P", "R", "S", "Ş", "T", "U", "Ü", "V", "Y", "Z"]

HEADERS = {
    "Authorization": f"Bearer {GROQ_API_KEY}",
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

def guncel_haberleri_cek():
    basliklar = []
    rss_urls = [
        "https://news.google.com/rss/search?q=S%C3%BCper+Lig+futbol&hl=tr&gl=TR&ceid=TR:tr",
        "https://news.google.com/rss/search?q=%C5%9Eampiyonlar+Ligi+Premier+Lig&hl=tr&gl=TR&ceid=TR:tr"
    ]
    for url in rss_urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                xml_data = resp.read()
                root = ET.fromstring(xml_data)
                for item in root.findall(".//item")[:6]:
                    title = item.find("title")
                    if title is not None and title.text:
                        basliklar.append(title.text.strip())
        except Exception:
            pass
    return " | ".join(basliklar[:10])

def json_ayikla(metin):
    metin = re.sub(r"^```(?:json)?\s*|\s*```$", "", metin.strip())
    bas, son = metin.find("{"), metin.rfind("}")
    if bas != -1 and son != -1:
        metin = metin[bas:son+1]
    return json.loads(metin)

def kategori_sorulari_uret(kat, haber_ozeti):
    prompt = f"""Kategori: {kat['ad']} ({kat['odak']}). Gündem: {haber_ozeti}
Bu harflerle başlayan 1-2 kelimelik (BÜYÜK HARF, noktalama yok) net futbol cevapları ve kısa sorular üret: {','.join(HARFLER)}
Sadece JSON döndür: {{"sorular":[{{"harf":"A","soru":"...","cevap":"..."}}]}}"""

    url = "https://api.groq.com/openai/v1/chat/completions"
    payload = {
        "model": "qwen/qwen3-32b" if False else "qwen/qwen3.8-27b",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
        "max_tokens": 2200
    }

    for deneme in range(3):
        try:
            req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=HEADERS)
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                content = result["choices"][0]["message"]["content"]
                parsed = json_ayikla(content)
                sorular = parsed.get("sorular", [])
                if sorular:
                    print(f"  -> {len(sorular)} soru uretildi.")
                    return sorular
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print("  -> Hiz siniri beklentisi (25 sn)...")
                time.sleep(25)
            else:
                print(f"  -> HTTP {e.code}, tekrar deneniyor...")
                time.sleep(5)
        except Exception as e:
            print(f"  -> Hata ({e}), tekrar deneniyor...")
            time.sleep(5)
    return []

def main():
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY bulunamadi!")
    haber_ozeti = guncel_haberleri_cek()
    cikti = {
        "versiyon": datetime.utcnow().strftime("%Y.%m.%d.%H%M"),
        "guncelleme_tarihi": datetime.utcnow().strftime("%d.%m.%Y %H:%M UTC"),
        "kategoriler": {}
    }

    for i, kat in enumerate(KATEGORILER):
        print(f"Üretiliyor ({i+1}/{len(KATEGORILER)}): {kat['ad']}...")
        sorular = kategori_sorulari_uret(kat, haber_ozeti)
        temiz_sorular = []
        for s in sorular:
            cevap = s.get("cevap", "").strip().upper()
            harf = s.get("harf", "").strip().upper()
            if cevap and harf and cevap.startswith(harf):
                temiz_sorular.append({
                    "harf": harf,
                    "soru": s.get("soru", "").strip(),
                    "cevap": cevap
                })
        cikti["kategoriler"][kat["id"]] = {
            "ad": kat["ad"],
            "sorular": temiz_sorular
        }
        if i < len(KATEGORILER) - 1:
            time.sleep(15)

    with open("sorular.json", "w", encoding="utf-8") as f:
        json.dump(cikti, f, ensure_ascii=False, indent=2)
    print("sorular.json başarıyla oluşturuldu.")

if __name__ == "__main__":
    main()
