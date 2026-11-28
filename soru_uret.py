import os
import re
import time
import json
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "").strip()
DOSYA_ADI = "sorular.json"
HARF_BASI_MAX_SORU = 40
CALISMA_BASI_KATEGORI = 2

KATEGORILER = [
    {"id": "super_lig", "ad": "Süper Lig", "gundem_kullan": True, "odak": "Türkiye Süper Ligi kulüpleri, efsane ve güncel futbolcular, teknik direktörler, derbiler, stadyumlar, lakaplar ve kupa tarihi"},
    {"id": "premier_lig", "ad": "İngiltere Premier Lig", "gundem_kullan": False, "odak": "İngiltere Premier Lig kulüpleri, efsane ve güncel futbolcular, menajerler, gol kralları, ikonik stadyumlar ve kulüp lakapları"},
    {"id": "la_liga", "ad": "İspanya LaLiga", "gundem_kullan": False, "odak": "İspanya LaLiga kulüpleri, El Clasico yıldızları, Türk futbolcuların LaLiga kariyerleri, teknik direktörler ve stadyumlar"},
    {"id": "serie_a", "ad": "İtalya Serie A", "gundem_kullan": False, "odak": "İtalya Serie A kulüpleri, İtalya'da oynamış Türk yıldızlar, efsane oyuncular, teknik direktörler ve stadyumlar"},
    {"id": "bundesliga", "ad": "Almanya Bundesliga", "gundem_kullan": False, "odak": "Almanya Bundesliga kulüpleri, gol makineleri, teknik direktörler ve ikonik stadyumlar"},
    {"id": "ligue_1", "ad": "Fransa Ligue 1", "gundem_kullan": False, "odak": "Fransa Ligue 1 kulüpleri, yıldız futbolcular, teknik direktörler ve şampiyonluk tarihi"},
    {"id": "avrupa_kupalari", "ad": "Avrupa Geceleri", "gundem_kullan": True, "odak": "UEFA Şampiyonlar Ligi, Avrupa Ligi ve Konferans Ligi finalleri, Türk takımlarının Avrupa zaferleri (2000 UEFA Kupası vb.) ve unutulmaz maçlar"},
    {"id": "milli_turnuvalar", "ad": "Dünya & Uluslar Kupası", "gundem_kullan": False, "odak": "FIFA Dünya Kupası (özellikle 2002), Avrupa Şampiyonası (Euro 2008 vb.), UEFA Uluslar Ligi ve A Milli Takım efsaneleri"}
]

HARFLER = ["A", "B", "C", "Ç", "D", "E", "F", "G", "H", "İ", "K", "L", "M", "N", "O", "Ö", "P", "R", "S", "Ş", "T", "U", "Ü", "V", "Y", "Z"]

HEADERS = {
    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
    "Content-Type": "application/json",
    "HTTP-Referer": "https://github.com/trmehmetkaya/futbol",
    "X-Title": "Futbol Bilgi Yarismasi"
}

def eski_veriyi_yukle():
    if os.path.exists(DOSYA_ADI):
        try:
            with open(DOSYA_ADI, "r", encoding="utf-8") as f:
                veri = json.load(f)
                if veri.get("motor") != "openrouter_v2":
                    return {"kategoriler": {}}
                return veri
        except Exception:
            pass
    return {"kategoriler": {}}

def ucretsiz_modelleri_bul():
    oncelikli = [
        "meta-llama/llama-3.3-70b-instruct:free",
        "google/gemma-3-27b-it:free",
        "deepseek/deepseek-chat-v3-0324:free",
        "qwen/qwen-2.5-72b-instruct:free",
        "openrouter/free"
    ]
    try:
        req = urllib.request.Request("https://openrouter.ai/api/v1/models", headers=HEADERS)
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            ucretsizler = [
                m["id"] for m in data.get("data", [])
                if m["id"].endswith(":free") and "vision" not in m["id"] and "vl" not in m["id"]
            ]
            bulunan = [m for m in oncelikli if m in ucretsizler]
            for m in ucretsizler:
                if m not in bulunan and any(k in m for k in ["70b", "72b", "27b", "32b", "llama", "gemma", "deepseek", "qwen"]):
                    bulunan.append(m)
            if "openrouter/free" not in bulunan:
                bulunan.append("openrouter/free")
            return bulunan[:6]
    except Exception:
        return oncelikli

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
                        basliklar.append(title.text.split(" - ")[0].strip())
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

def llm_cagir(prompt, modeller):
    url = "https://openrouter.ai/api/v1/chat/completions"
    for model_adi in modeller:
        try:
            payload = {
                "model": model_adi,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.25
            }
            req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=HEADERS)
            with urllib.request.urlopen(req, timeout=75) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                content = result["choices"][0]["message"]["content"]
                parsed = json_ayikla(content)
                if parsed:
                    print(f"  -> Model basarili: {model_adi}")
                    return parsed
        except urllib.error.HTTPError as e:
            err = e.read().decode("utf-8", errors="ignore")
            print(f"  -> {model_adi} HTTP {e.code}: {err[:120]}")
            time.sleep(2)
        except Exception as e:
            print(f"  -> {model_adi} hata: {e}")
            time.sleep(2)
    return {}

def sorulari_denetle(kat_ad, ham_sorular, modeller):
    if not ham_sorular:
        return []
    prompt = f"""Sen titiz bir futbol editörüsün. "{kat_ad}" kategorisi için üretilen şu Passaparola sorularını denetle:
1. Futbol bilgisi yanlış olan veya uydurma isim/istatistik içeren maddeleri SİL.
2. Türkçe imlası bozuk olanları düzelt (ı, İ, ş, ğ, ü, ö, ç karakterlerini ve sonundaki "?" işaretini düzelt).
3. Cevabın ilk harfi "harf" alanıyla uyuşmayan maddeleri SİL.
Liste: {json.dumps(ham_sorular, ensure_ascii=False)}
Sadece JSON döndür: {{"sorular": [{{"harf": "A", "soru": "...", "cevap": "..."}}]}}"""
    denetlenmis = llm_cagir(prompt, modeller)
    return denetlenmis.get("sorular", ham_sorular)

def kategori_sorulari_uret(kat, haber_ozeti, mevcut_cevaplar, modeller):
    gundem_notu = f"Güncel futbol gündemi (sadece ilham için, haber sitesi/gazete sorma): {haber_ozeti}" if kat["gundem_kullan"] and haber_ozeti else ""
    yasakli_str = ", ".join(list(mevcut_cevaplar)[:40])

    prompt = f"""Sen Türkiye'nin en yaratıcı ve bilgili futbol bilgi yarışması (Passaparola / Parolla) soru yazarısın.
SADECE şu kategoriye ait sorular yaz: {kat['ad']} ({kat['odak']}). Başka liglerden soru KARIŞTIRMA!
{gundem_notu}

Şu harfler için Passaparola / Parolla sorusu üret: {', '.join(HARFLER)}

SORU ÇEŞİTLİLİĞİ ŞABLONU (26 harfe aşağıdaki farklı soru tiplerini dengeli dağıt, hep aynı kalıpta soru yazma!):
- KLASİK BİLGİ & KUPA: ("Kara Kartallar lakabı hangi takıma aittir?", "Şampiyonlar Ligi'ni en çok kazanan kulüp hangisidir?")
- KARŞILAŞMA / MAÇLAR: ("2000 UEFA Kupası finalinde Galatasaray hangi İngiliz kulübüyle karşılaştı?", "2005 İstanbul finalinde Liverpool hangi takıma karşı geri döndü?")
- BEN KİMİM? (3 İPUÇLU): ("İpucu 1: 1972 doğumluyum. İpucu 2: Santrfor oynadım. İpucu 3: A Milli formayla 51 gol attım. Ben kimim?")
- KARİYER / TRANSFER: ("Arda Güler, Fenerbahçe'den sonra hangi İspanyol devine transfer oldu?")
- EFSANE GOL / UNUTULMAZ AN: ("Euro 2008'de Çek Cumhuriyeti'ne karşı geri dönüş gollerini atan milli yıldızımız kimdir?")
- TEKNİK DİREKTÖR & STADYUM/ŞEHİR: ("2002 Dünya Kupası'nda A Milli Takımımızı üçüncülüğe taşıyan teknik direktör kimdir?", "Old Trafford stadyumu hangi İngiliz şehrindedir?")
- LAKAP / TEZAHÜRAT & FUTBOL TERİMİ: ("'Yaşlı Hanım' lakabı hangi İtalyan kulübüne aittir?", "Bir futbolcunun aynı maçta üç gol atmasına ne ad verilir?")

KESİN DOĞRULUK VE İMLA KURALLARI:
1. Yalnızca %100 kesin bildiğin gerçek futbol bilgilerine dayalı sorular yaz.
2. 2026 yılındayız: Takımından ayrılmış olabilecek futbolcular için "oynar" yerine "forma giymiştir / yıldızlaşmıştır" gibi kesin doğru ifadeler kullan.
3. Kusursuz Türkçe imla kullan (ı, İ, ş, ğ, ü, ö, ç harflerini eksiksiz kullan ve her sorunun sonuna "?" koy).
4. Cevap MUTLAKA ilgili harfle başlayan 1-2 kelimelik, TAMAMEN BÜYÜK HARF, noktalama işaretsiz gerçek bir cevap olmalıdır.
5. Türkçe İ ve I harflerine uy: "İ" harfi için cevap "İ" ile başlamalı.
6. Daha önce sorulan şu cevapları tekrar kullanma: [{yasakli_str}]

Sadece geçerli JSON döndür:
{{"sorular": [{{"harf": "A", "soru": "Soru metni?", "cevap": "CEVAP"}}]}}"""

    parsed = llm_cagir(prompt, modeller)
    ham_liste = parsed.get("sorular", [])
    print(f"  -> Ham uretim: {len(ham_liste)} soru. Hakem denetimi yapiliyor...")
    onayli = sorulari_denetle(kat["ad"], ham_liste, modeller)
    print(f"  -> Onaylanan: {len(onayli)} soru.")
    return onayli

def main():
    if not OPENROUTER_API_KEY:
        raise ValueError("OPENROUTER_API_KEY bulunamadi! Settings > Secrets > Actions altina ekleyin.")

    modeller = ucretsiz_modelleri_bul()
    print(f"Aktif ucretsiz modeller: {modeller}")

    eski_veri = eski_veriyi_yukle()
    haber_ozeti = guncel_haberleri_cek()
    bugun_str = datetime.utcnow().strftime("%Y-%m-%d")

    cikti = {
        "motor": "openrouter_v2",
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
        yeni_ham = kategori_sorulari_uret(kat, haber_ozeti, mevcut_cevaplar, modeller)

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
