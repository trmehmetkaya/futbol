import os
import re
import time
import json
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
DOSYA_ADI = "sorular.json"
HARF_BASI_MAX_SORU = 40

KATEGORILER = [
    {"id": "super_lig", "ad": "Süper Lig", "gundem_kullan": True, "odak": "Türkiye Süper Ligi takımları, yıldız futbolcular, teknik direktörler, gol kralları, derbiler ve stadyumlar"},
    {"id": "premier_lig", "ad": "İngiltere Premier Lig", "gundem_kullan": False, "odak": "İngiltere Premier Lig kulüpleri, efsane ve güncel futbolcular, menajerler, gol kralları ve ikonik stadyumlar"},
    {"id": "la_liga", "ad": "İspanya LaLiga", "gundem_kullan": False, "odak": "İspanya LaLiga kulüpleri, El Clasico yıldızları, teknik direktörler, stadyumlar ve gol kralları"},
    {"id": "serie_a", "ad": "İtalya Serie A", "gundem_kullan": False, "odak": "İtalya Serie A kulüpleri, efsane ve güncel yıldız oyuncular, teknik direktörler ve stadyumlar"},
    {"id": "bundesliga", "ad": "Almanya Bundesliga", "gundem_kullan": False, "odak": "Almanya Bundesliga kulüpleri, gol makineleri, teknik direktörler ve ikonik stadyumlar"},
    {"id": "ligue_1", "ad": "Fransa Ligue 1", "gundem_kullan": False, "odak": "Fransa Ligue 1 kulüpleri, yıldız futbolcular, teknik direktörler ve şampiyonluk tarihi"},
    {"id": "avrupa_kupalari", "ad": "Avrupa Geceleri", "gundem_kullan": True, "odak": "UEFA Şampiyonlar Ligi, Avrupa Ligi ve Konferans Ligi finalleri, şampiyonlar, gol kralları ve unutulmaz maçlar"},
    {"id": "milli_turnuvalar", "ad": "Dünya & Uluslar Kupası", "gundem_kullan": False, "odak": "FIFA Dünya Kupası, Avrupa Futbol Şampiyonası ve UEFA Uluslar Ligi tarihi, şampiyon ülkeler ve A Milli Takım yıldızları"}
]

HARF_GRUP_1 = ["A", "B", "C", "Ç", "D", "E", "F", "G", "H", "İ", "K", "L", "M"]
HARF_GRUP_2 = ["N", "O", "Ö", "P", "R", "S", "Ş", "T", "U", "Ü", "V", "Y", "Z"]

HEADERS = {
    "Authorization": f"Bearer {GROQ_API_KEY}",
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

YASAKLI_CEVAPLAR = {"BİR", "İKİ", "ÜÇ", "SÜPER", "HABERTÜRK", "FANATİK", "FOTOMAÇ", "HÜRRİYET", "İNTERNET HABER", "İNTERNET"}

def eski_veriyi_yukle():
    if os.path.exists(DOSYA_ADI):
        try:
            with open(DOSYA_ADI, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"kategoriler": {}}

def guncel_haberleri_cek():
    basliklar = []
    rss_urls = [
        "https://news.google.com/rss/search?q=S%C3%BCper+Lig+gol+transfer&hl=tr&gl=TR&ceid=TR:tr",
        "https://news.google.com/rss/search?q=%C5%9Eampiyonlar+Ligi+ma%C3%A7+gol&hl=tr&gl=TR&ceid=TR:tr"
    ]
    for url in rss_urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                root = ET.fromstring(resp.read())
                for item in root.findall(".//item")[:5]:
                    title = item.find("title")
                    if title is not None and title.text:
                        # Haber sitesi adını (- Fanatik vb.) temizle
                        temiz = title.text.split(" - ")[0].strip()
                        basliklar.append(temiz)
        except Exception:
            pass
    return " | ".join(basliklar[:8])

def json_ayikla(metin):
    metin = re.sub(r"<think>.*?</think>", "", metin, flags=re.DOTALL).strip()
    metin = re.sub(r"^```(?:json)?\s*|\s*```$", "", metin.strip())
    bas, son = metin.find("{"), metin.rfind("}")
    if bas != -1 and son != -1:
        metin = metin[bas:son+1]
    return json.loads(metin)

def grup_soru_uret(kat, harf_listesi, haber_ozeti, mevcut_cevaplar):
    gundem_notu = f"Güncel maç/transfer ipuçları (sadece ilham için, haber sitesi sorma): {haber_ozeti}" if kat["gundem_kullan"] and haber_ozeti else ""
    yasakli_str = ", ".join(list(mevcut_cevaplar)[:35])

    prompt = f"""Sen profesyonel bir futbol bilgi yarışması (Passaparola / Parolla) soru yazarısın.
SADECE şu kategoriye ait sorular yaz: {kat['ad']} ({kat['odak']}). Başka liglerden soru KARIŞTIRMA!
{gundem_notu}

Şu harfler için tam {len(harf_listesi)} adet soru üret: {', '.join(harf_listesi)}

KESİN KURALLAR:
1. Cevap MUTLAKA o harfle başlayan gerçek bir FUTBOLCU ADI/SOYADI, KULÜP ADI, TEKNİK DİREKTÖR, STADYUM, MİLLİ TAKIM veya FUTBOL TERİMİ olmalıdır (Örnek: "ICARDI", "ANFIELD", "GUARDIOLA", "BARCELONA", "OFSAYT", "MARACANA").
2. ASLA gazete, televizyon kanalı, haber sitesi adı veya "BİR, İKİ" gibi sayılar cevap olamaz.
3. Cevaplar TAMAMEN BÜYÜK HARF (Türkçe İ, I, Ğ, Ü, Ş, Ö, Ç kurallarına uygun) ve en fazla 2 kelime olmalıdır.
4. Sorular tek cümlelik, net, akıcı ve televizyon yarışması kalitesinde olmalıdır.
5. Daha önce sorulan şu cevapları tekrar kullanma: [{yasakli_str}]

Sadece geçerli JSON döndür:
{{"sorular":[{{"harf":"{harf_listesi[0]}","soru":"...","cevap":"..."}}]}}"""

    url = "https://api.groq.com/openai/v1/chat/completions"
    payload = {
        "model": "qwen/qwen3.8-27b",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
        "max_tokens": 1800
    }

    for _ in range(3):
        try:
            req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=HEADERS)
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                content = result["choices"][0]["message"]["content"]
                parsed = json_ayikla(content)
                return parsed.get("sorular", [])
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(20)
            else:
                time.sleep(5)
        except Exception:
            time.sleep(5)
    return []

def main():
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY bulunamadi!")

    eski_veri = eski_veriyi_yukle()
    haber_ozeti = guncel_haberleri_cek()
    bugun_str = datetime.utcnow().strftime("%Y-%m-%d")

    cikti = {
        "versiyon": datetime.utcnow().strftime("%Y.%m.%d.%H%M"),
        "guncelleme_tarihi": datetime.utcnow().strftime("%d.%m.%Y %H:%M UTC"),
        "kategoriler": {}
    }

    for i, kat in enumerate(KATEGORILER):
        kat_id = kat["id"]
        # Eski saçma soruları temizle, sadece kaliteli olanları koru
        eski_sorular = [
            s for s in eski_veri.get("kategoriler", {}).get(kat_id, {}).get("sorular", [])
            if s.get("cevap", "").strip().upper() not in YASAKLI_CEVAPLAR
            and "sitesi" not in s.get("soru", "").lower()
            and "gazete" not in s.get("soru", "").lower()
        ]
        mevcut_cevaplar = {s.get("cevap", "").strip().upper() for s in eski_sorular}

        print(f"Üretiliyor ({i+1}/{len(KATEGORILER)}): {kat['ad']}...")
        ham_1 = grup_soru_uret(kat, HARF_GRUP_1, haber_ozeti, mevcut_cevaplar)
        time.sleep(8)
        ham_2 = grup_soru_uret(kat, HARF_GRUP_2, haber_ozeti, mevcut_cevaplar)

        yeni_temiz = []
        eklenen = 0
        for s in (ham_1 + ham_2):
            cevap = s.get("cevap", "").strip().upper()
            harf = s.get("harf", "").strip().upper()
            soru_metni = s.get("soru", "").strip()
            if (
                cevap and harf and soru_metni
                and cevap.startswith(harf)
                and cevap not in mevcut_cevaplar
                and cevap not in YASAKLI_CEVAPLAR
                and "site" not in soru_metni.lower()
                and "gazete" not in soru_metni.lower()
            ):
                mevcut_cevaplar.add(cevap)
                yeni_temiz.append({
                    "id": f"{kat_id}_{harf}_{int(time.time())}_{eklenen}",
                    "harf": harf,
                    "soru": soru_metni,
                    "cevap": cevap,
                    "eklenme_tarihi": bugun_str
                })
                eklenen += 1

        birlesik = yeni_temiz + eski_sorular
        harf_sayac = {}
        son_liste = []
        for item in birlesik:
            h = item.get("harf", "")
            harf_sayac[h] = harf_sayac.get(h, 0) + 1
            if harf_sayac[h] <= HARF_BASI_MAX_SORU:
                son_liste.append(item)

        print(f"  -> +{eklenen} kaliteli soru eklendi. Toplam havuz: {len(son_liste)}")
        cikti["kategoriler"][kat_id] = {
            "ad": kat["ad"],
            "sorular": son_liste
        }
        if i < len(KATEGORILER) - 1:
            time.sleep(10)

    with open(DOSYA_ADI, "w", encoding="utf-8") as f:
        json.dump(cikti, f, ensure_ascii=False, indent=2)
    print("sorular.json basariyla guncellendi.")

if __name__ == "__main__":
    main()
