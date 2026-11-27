import os
import re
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

def uygun_modelleri_getir():
    req = urllib.request.Request("https://api.groq.com/openai/v1/models", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        tum = [m["id"] for m in data.get("data", [])]
        filtrelenmis = [
            m for m in tum
            if not any(x in m.lower() for x in ["whisper", "guard", "tts", "vision", "safeguard"])
        ]
        # En iyi sohbet modellerini öne al
        oncelik = ["llama", "qwen", "gemma", "mistral", "gpt-oss"]
        sirali = []
        for p in oncelik:
            for m in filtrelenmis:
                if p in m.lower() and m not in sirali:
                    sirali.append(m)
        for m in filtrelenmis:
            if m not in sirali:
                sirali.append(m)
        return sirali

def guncel_haberleri_cek():
    basliklar = []
    # Google News RSS (engel yemeyen en kararlı güncel spor haber kaynağı)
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
                for item in root.findall(".//item")[:10]:
                    title = item.find("title")
                    if title is not None and title.text:
                        basliklar.append(title.text.strip())
        except Exception as e:
            print(f"RSS uyarisi ({url}): {e}")
    return "\n".join(basliklar[:18])

def json_ayikla(metin):
    metin = metin.strip()
    # Kod bloğu varsa temizle
    metin = re.sub(r"^```(?:json)?\s*", "", metin)
    metin = re.sub(r"\s*```$", "", metin)
    bas = metin.find("{")
    son = metin.rfind("}")
    if bas != -1 and son != -1:
        metin = metin[bas:son+1]
    return json.loads(metin)

def kategori_sorulari_uret(kat, haber_ozeti, modeller):
    prompt = f"""Sen Türkiye'nin en iyi futbol bilgi yarışması editörüsün.
Kategori: {kat['ad']} ({kat['odak']})
Güncel Futbol Gündemi Özeti:
{haber_ozeti}

Görev: Bu kategori için tam {len(HARFLER)} adet (her harf için 1 soru) Parolla / Passaparola tarzı soru-cevap üret.
Harfler sırasıyla: {', '.join(HARFLER)}

KESİN KURALLAR:
1. Her sorunun cevabı MUTLAKA ilgili harf ile başlamalıdır (Türkçe karakterlere dikkat et: İ ile başlayan cevap I ile başlamamalı, Ö ile O karışmamalı).
2. Cevaplar tek kelime veya en fazla iki kelimelik net futbolcu adı/soyadı, kulüp adı, teknik direktör, stadyum veya futbol terimi olmalıdır (Örnek: "ICARDI", "MOURINHO", "ANFIELD", "GALATASARAY", "HAT TRICK").
3. Cevaplar TAMAMEN BÜYÜK HARF (Türkçe büyük harf: İ, I, Ğ, Ü, Ş, Ö, Ç) ve noktalama işaretsiz olmalıdır.
4. Sorular kısa, net, akıcı ve güncel bilgileri de içeren futbol soruları olmalıdır.
5. Çıktı olarak SADECE geçerli bir JSON objesi ver, başına veya sonuna hiçbir açıklama ekleme.

İstenen JSON formatı:
{{
  "sorular": [
    {{"harf": "A", "soru": "Soru metni...", "cevap": "CEVAP"}}
  ]
}}"""

    url = "https://api.groq.com/openai/v1/chat/completions"
    son_hata = None
    for model_adi in modeller:
        try:
            payload = {
                "model": model_adi,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.4
            }
            req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=HEADERS)
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                content = result["choices"][0]["message"]["content"]
                parsed = json_ayikla(content)
                sorular = parsed.get("sorular", [])
                if sorular:
                    print(f"  -> {model_adi} ile {len(sorular)} soru uretildi.")
                    return sorular
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            print(f"  -> {model_adi} atlandi ({e.code}): {err_body[:150]}")
            son_hata = e
        except Exception as e:
            print(f"  -> {model_adi} atlandi: {e}")
            son_hata = e
    raise RuntimeError(f"Hicbir model soru uretemedi. Son hata: {son_hata}")

def main():
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY bulunamadi!")
    modeller = uygun_modelleri_getir()
    print(f"Denenebilir modeller: {modeller}")
    haber_ozeti = guncel_haberleri_cek()
    print(f"Cekilen haber sayisi: {len(haber_ozeti.splitlines())}")

    cikti = {
        "versiyon": datetime.utcnow().strftime("%Y.%m.%d.%H%M"),
        "guncelleme_tarihi": datetime.utcnow().strftime("%d.%m.%Y %H:%M UTC"),
        "kategoriler": {}
    }

    for kat in KATEGORILER:
        print(f"Üretiliyor: {kat['ad']}...")
        sorular = kategori_sorulari_uret(kat, haber_ozeti, modeller)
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

    with open("sorular.json", "w", encoding="utf-8") as f:
        json.dump(cikti, f, ensure_ascii=False, indent=2)
    print("sorular.json başarıyla oluşturuldu.")

if __name__ == "__main__":
    main()
