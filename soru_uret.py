import os
import re
import time
import json
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
DOSYA_ADI = "sorular.json"
HARF_BASI_MAX_SORU = 40
CALISMA_BASI_KATEGORI = 4  # Her çalışmada en az sorusu olan 4 kategoriyi doldurur (~25 sn sürer)

KATEGORILER = [
    {"id": "super_lig", "ad": "Süper Lig", "gundem_kullan": True, "odak": "Türkiye Süper Ligi kulüpleri, efsane ve güncel futbolcular, teknik direktörler, gol kralları, derbiler ve stadyumlar"},
    {"id": "premier_lig", "ad": "İngiltere Premier Lig", "gundem_kullan": False, "odak": "İngiltere Premier Lig kulüpleri, efsane ve güncel futbolcular, menajerler, gol kralları ve ikonik stadyumlar"},
    {"id": "la_liga", "ad": "İspanya LaLiga", "gundem_kullan": False, "odak": "İspanya LaLiga kulüpleri, El Clasico yıldızları, teknik direktörler, stadyumlar ve gol kralları"},
    {"id": "serie_a", "ad": "İtalya Serie A", "gundem_kullan": False, "odak": "İtalya Serie A kulüpleri, efsane ve güncel yıldız oyuncular, teknik direktörler ve stadyumlar"},
    {"id": "bundesliga", "ad": "Almanya Bundesliga", "gundem_kullan": False, "odak": "Almanya Bundesliga kulüpleri, gol makineleri, teknik direktörler ve ikonik stadyumlar"},
    {"id": "ligue_1", "ad": "Fransa Ligue 1", "gundem_kullan": False, "odak": "Fransa Ligue 1 kulüpleri, yıldız futbolcular, teknik direktörler ve şampiyonluk tarihi"},
    {"id": "avrupa_kupalari", "ad": "Avrupa Geceleri", "gundem_kullan": True, "odak": "UEFA Şampiyonlar Ligi, Avrupa Ligi ve Konferans Ligi finalleri, şampiyonlar, gol kralları ve unutulmaz maçlar"},
    {"id": "milli_turnuvalar", "ad": "Dünya & Uluslar Kupası", "gundem_kullan": False, "odak": "FIFA Dünya Kupası, Avrupa Futbol Şampiyonası ve UEFA Uluslar Ligi tarihi, şampiyon ülkeler ve A Milli Takım yıldızları"}
]

HARFLER = ["A", "B", "C", "Ç", "D", "E", "F", "G", "H", "İ", "K", "L", "M", "N", "O", "Ö", "P", "R", "S", "Ş", "T", "U", "Ü", "V", "Y", "Z"]

def eski_veriyi_yukle():
    if os.path.exists(DOSYA_ADI):
        try:
            with open(DOSYA_ADI, "r", encoding="utf-8") as f:
                veri = json.load(f)
                # Eski küçük modelin ürettiği hatalı ilk partiyi temizle
                if veri.get("motor") != "gemini":
                    return {"kategoriler": {}}
                return veri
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
                        temiz = title.text.split(" - ")[0].strip()
                        basliklar.append(temiz)
        except Exception:
            pass
    return " | ".join(basliklar[:8])

def gemini_cagir(prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json"
        }
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        result = json.loads(resp.read().decode("utf-8"))
        text = result["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)

def kategori_sorulari_uret(kat, haber_ozeti, mevcut_cevaplar):
    gundem_notu = f"Güncel futbol gündemi (sadece ilham için, haber sitesi/gazete sorma): {haber_ozeti}" if kat["gundem_kullan"] and haber_ozeti else ""
    yasakli_str = ", ".join(list(mevcut_cevaplar)[:40])

    prompt = f"""Sen Türkiye'nin en titiz ve bilgili futbol ansiklopedisi yazarısın.
SADECE şu kategoriye ait sorular yaz: {kat['ad']} ({kat['odak']}). Başka liglerden soru KARIŞTIRMA!
{gundem_notu}

Şu 26 harfin HER BİRİ İÇİN tam 1 adet olmak üzere 26 adet Passaparola / Parolla sorusu üret: {', '.join(HARFLER)}

KESİN DOĞRULUK VE KALİTE KURALLARI:
1. Yalnızca %100 kesin bildiğin, gerçek futbol tarihi ve güncel futbol bilgilerine dayalı sorular yaz. Emin olmadığın sezon/gol kralı istatistiğini ASLA uydurma!
2. Cevap MUTLAKA ilgili harfle başlayan gerçek bir FUTBOLCU ADI/SOYADI, KULÜP ADI, TEKNİK DİREKTÖR, STADYUM, MİLLİ TAKIM veya FUTBOL TERİMİ olmalıdır (Örnek: "ICARDI", "ANFIELD", "GUARDIOLA", "BARCELONA", "OFSAYT", "MARACANA", "HAGİ", "ALEX DE SOUZA").
3. Türkçe İ ve I harflerine kesinlikle uy: "İ" harfi için cevap "İ" ile başlamalı (Örn: İCARDİ değil ICARDI I ile başlar; İ harfi için İNTER, İSPANYA, İLHAN MANSIZ, İSMAİL KARTAL gibi gerçek İ ile başlayan cevaplar kullan).
4. Cevaplar TAMAMEN BÜYÜK HARF, noktalama işaretsiz ve en fazla 2 kelime olmalıdır.
5. Daha önce sorulan şu cevapları tekrar kullanma: [{yasakli_str}]

JSON şeması:
{{
  "sorular": [
    {{"harf": "A", "soru": "Net, tek cümlelik soru metni", "cevap": "CEVAP"}}
  ]
}}"""

    try:
        parsed = gemini_cagir(prompt)
        return parsed.get("sorular", [])
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="ignore")
        print(f"  -> Gemini HTTP {e.code}: {err[:200]}")
    except Exception as e:
        print(f"  -> Gemini hatasi: {e}")
    return []

def main():
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY bulunamadi!")

    eski_veri = eski_veriyi_yukle()
    haber_ozeti = guncel_haberleri_cek()
    bugun_str = datetime.utcnow().strftime("%Y-%m-%d")

    cikti = {
        "motor": "gemini",
        "versiyon": datetime.utcnow().strftime("%Y.%m.%d.%H%M"),
        "guncelleme_tarihi": datetime.utcnow().strftime("%d.%m.%Y %H:%M UTC"),
        "kategoriler": {}
    }

    # Önce tüm kategorilerin mevcut verisini yükle
    for kat in KATEGORILER:
        kat_id = kat["id"]
        eski_sorular = eski_veri.get("kategoriler", {}).get(kat_id, {}).get("sorular", [])
        cikti["kategoriler"][kat_id] = {
            "ad": kat["ad"],
            "sorular": eski_sorular
        }

    # En az sorusu olan 4 kategoriyi seç (böylece 2 çalıştırmada 8 kategori eksiksiz dolar)
    sirali_kategoriler = sorted(
        KATEGORILER,
        key=lambda k: len(cikti["kategoriler"][k["id"]]["sorular"])
    )[:CALISMA_BASI_KATEGORI]

    for i, kat in enumerate(sirali_kategoriler):
        kat_id = kat["id"]
        eski_sorular = cikti["kategoriler"][kat_id]["sorular"]
        mevcut_cevaplar = {s.get("cevap", "").strip().upper() for s in eski_sorular}

        print(f"Üretiliyor ({i+1}/{len(sirali_kategoriler)}): {kat['ad']} (Mevcut: {len(eski_sorular)})...")
        yeni_ham = kategori_sorulari_uret(kat, haber_ozeti, mevcut_cevaplar)

        yeni_temiz = []
        eklenen = 0
        for s in yeni_ham:
            cevap = s.get("cevap", "").strip().upper()
            harf = s.get("harf", "").strip().upper()
            soru_metni = s.get("soru", "").strip()
            if cevap and harf and soru_metni and cevap.startswith(harf) and cevap not in mevcut_cevaplar:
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

        print(f"  -> +{eklenen} kaliteli soru eklendi. Toplam: {len(son_liste)}")
        cikti["kategoriler"][kat_id]["sorular"] = son_liste
        if i < len(sirali_kategoriler) - 1:
            time.sleep(4)

    with open(DOSYA_ADI, "w", encoding="utf-8") as f:
        json.dump(cikti, f, ensure_ascii=False, indent=2)
    print("sorular.json basariyla guncellendi.")

if __name__ == "__main__":
    main()
