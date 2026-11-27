import os
import json
import urllib.request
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

def aktif_model_bul():
    req = urllib.request.Request("https://api.groq.com/openai/v1/models", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        modeller = [m["id"] for m in data.get("data", [])]
        tercihler = ["llama-3.3-70b-versatile", "llama-3.1-70b-versatile", "llama3-70b-8192", "llama-3.1-8b-instant", "gemma2-9b-it"]
        for t in tercihler:
            if t in modeller:
                return t
        for m in modeller:
            if "whisper" not in m and "guard" not in m and "tts" not in m:
                return m
    return "llama-3.1-8b-instant"

def guncel_haberleri_cek():
    basliklar = []
    rss_urls = [
        "https://www.trtspor.com.tr/futbol_sondakika.rss",
        "https://feeds.bbci.co.uk/sport/football/rss.xml"
    ]
    for url in rss_urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                xml_data = resp.read()
                root = ET.fromstring(xml_data)
                for item in root.findall(".//item")[:12]:
                    title = item.find("title")
                    if title is not None and title.text:
                        basliklar.append(title.text.strip())
        except Exception:
            pass
    return "\n".join(basliklar[:20])

def kategori_sorulari_uret(kat, haber_ozeti, model_adi):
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
5. Sadece geçerli bir JSON objesi döndür, başka hiçbir açıklama yazma.

İstenen JSON formatı:
{{
  "sorular": [
    {{"harf": "A", "soru": "Soru metni...", "cevap": "CEVAP"}}
  ]
}}"""

    url = "https://api.groq.com/openai/v1/chat/completions"
    payload = {
        "model": model_adi,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.4,
        "response_format": {"type": "json_object"}
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as resp:
        result = json.loads(resp.read().decode("utf-8"))
        content = result["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        return parsed.get("sorular", [])

def main():
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY bulunamadi!")
    model_adi = aktif_model_bul()
    print(f"Kullanilan model: {model_adi}")
    haber_ozeti = guncel_haberleri_cek()
    cikti = {
        "versiyon": datetime.utcnow().strftime("%Y.%m.%d.%H%M"),
        "guncelleme_tarihi": datetime.utcnow().strftime("%d.%m.%Y %H:%M UTC"),
        "kategoriler": {}
    }

    for kat in KATEGORILER:
        print(f"Üretiliyor: {kat['ad']}...")
        sorular = kategori_sorulari_uret(kat, haber_ozeti, model_adi)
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
