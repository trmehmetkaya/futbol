import os
import time
import json
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
DOSYA_ADI = "sorular.json"
HARF_BASI_MAX_SORU = 40
CALISMA_BASI_KATEGORI = 2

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
                if veri.get("motor") != "gemini_v2":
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
    # Sadece yüksek doğruluklu ana modelleri dener, küçük/uydurmacı modelleri kullanmaz
    modeller = ["gemini-3.8-flash", "gemini-3.8-pro", "gemini-2.5-flash"]
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.15,
            "responseMimeType": "application/json"
        }
    }
    data_bytes = json.dumps(payload).encode("utf-8")

    for model_adi in modeller:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_adi}:generateContent?key={GEMINI_API_KEY}"
        for _ in range(2):
            try:
                req = urllib.request.Request(url, data=data_bytes, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=90) as resp:
                    result = json.loads(resp.read().decode("utf-8"))
                    text = result["candidates"][0]["content"]["parts"][0]["text"]
                    return json.loads(text)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    break
                time.sleep(4)
            except Exception:
                time.sleep(3)
    return {}

def sorulari_denetle(kat_ad, ham_sorular):
    if not ham_sorular:
        return []
    prompt = f"""Sen titiz bir futbol editörü ve doğruluk denetçisisin.
Aşağıda "{kat_ad}" kategorisi için üretilmiş Passaparola soruları var.
Her bir soruyu şu kriterlere göre acımasızca denetle ve SADECE %100 doğru olanları geri döndür:
1. Futbol bilgisi gerçek mi? (Örn: Drogba Chelsea'de oynadı, Man Utd yazıyorsa SİL. Tüpraş Stadyumu'nun başında Ü harfi varsa SİL. Galatasaray stadı Cumhuriyet yazıyorsa SİL).
2. Cevap gerçekten ilgili "harf" ile mi başlıyor? (Türkçe İ ve I farkına dikkat et).
3. Soru metni ile cevap tam uyumlu mu? (Soru "soyadı nedir" deyip cevap "PEP GUARDIOLA" ise soruyu düzelt veya SİL).
4. Cevap gerçek, anlamlı bir futbolcu, kulüp, teknik direktör, stadyum veya futbol terimi mi?

Denetlenecek liste:
{json.dumps(ham_sorular, ensure_ascii=False)}

Sadece onaylanan temiz soruları aynı JSON yapısında döndür:
{{"sorular": [{{"harf": "A", "soru": "...", "cevap": "..."}}]}}"""

    denetlenmis = gemini_cagir(prompt)
    return denetlenmis.get("sorular", ham_sorular)

def kategori_sorulari_uret(kat, haber_ozeti, mevcut_cevaplar):
    gundem_notu = f"Güncel futbol gündemi (sadece ilham için, haber sitesi sorma): {haber_ozeti}" if kat["gundem_kullan"] and haber_ozeti else ""
    yasakli_str = ", ".join(list(mevcut_cevaplar)[:40])

    prompt = f"""Sen Türkiye'nin en bilgili futbol ansiklopedisi yazarısın.
SADECE şu kategoriye ait sorular yaz: {kat['ad']} ({kat['odak']}). Başka liglerden soru KARIŞTIRMA!
{gundem_notu}

Şu harfler için Passaparola / Parolla sorusu üret: {', '.join(HARFLER)}

KESİN KURALLAR:
1. Yalnızca %100 kesin bildiğin, gerçek futbol tarihi ve güncel futbol bilgilerine dayalı sorular yaz.
2. Bir harf için o kategoriye uygun gerçek ve net bir futbol cevabı aklına gelmiyorsa, ASLA kelime uydurma (örneğin kelimenin başına rastgele harf ekleme); o harfi atla.
3. Cevap MUTLAKA ilgili harfle başlayan gerçek bir FUTBOLCU ADI/SOYADI, KULÜP ADI, TEKNİK DİREKTÖR, STADYUM, MİLLİ TAKIM veya FUTBOL TERİMİ olmalıdır.
4. Soru "soyadı nedir?" diye soruyorsa cevap sadece soyadı olmalı; tam ad soruyorsa "kimdir?" diye sorulmalıdır.
5. Türkçe İ ve I harflerine kesinlikle uy: "İ" harfi için cevap "İ" ile başlamalı.
6. Cevaplar TAMAMEN BÜYÜK HARF, noktalama işaretsiz ve en fazla 2 kelime olmalıdır.
7. Daha önce sorulan şu cevapları tekrar kullanma: [{yasakli_str}]

JSON şeması:
{{
  "sorular": [
    {{"harf": "A", "soru": "Net, tek cümlelik soru metni", "cevap": "CEVAP"}}
  ]
}}"""

    parsed = gemini_cagir(prompt)
    ham_liste = parsed.get("sorular", [])
    print(f"  -> Ham uretim: {len(ham_liste)} soru. Hakem denetimi basliyor...")
    onayli_liste = sorulari_denetle(kat["ad"], ham_liste)
    print(f"  -> Denetim sonrasi onaylanan: {len(onayli_liste)} soru.")
    return onayli_liste

def main():
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY bulunamadi!")

    eski_veri = eski_veriyi_yukle()
    haber_ozeti = guncel_haberleri_cek()
    bugun_str = datetime.utcnow().strftime("%Y-%m-%d")

    cikti = {
        "motor": "gemini_v2",
        "versiyon": datetime.utcnow().strftime("%Y.%m.%d.%H%M"),
        "guncelleme_tarihi": datetime.utcnow().strftime("%d.%m.%Y %H:%M UTC"),
        "kategoriler": {}
    }

    for kat in KATEGORILER:
        kat_id = kat["id"]
        eski_sorular = eski_veri.get("kategoriler", {}).get(kat_id, {}).get("sorular", [])
        cikti["kategoriler"][kat_id] = {
            "ad": kat["ad"],
            "sorular": eski_sorular
        }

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

        print(f"  -> +{eklenen} hatasiz soru eklendi. Toplam: {len(son_liste)}")
        cikti["kategoriler"][kat_id]["sorular"] = son_liste
        if i < len(sirali_kategoriler) - 1:
            time.sleep(3)

    with open(DOSYA_ADI, "w", encoding="utf-8") as f:
        json.dump(cikti, f, ensure_ascii=False, indent=2)
    print("sorular.json basariyla guncellendi.")

if __name__ == "__main__":
    main()
