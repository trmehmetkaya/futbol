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

# Sadece Türkçe dil ve genel kültür kalitesi yüksek büyük modeller (küçük uydurmacı modeller yasaklandı)
KALITELI_MODELLER = [
    "google/gemma-3-27b-it:free",
    "meta-llama/llama-3.3-70b-instruct:free",
    "qwen/qwen-2.5-72b-instruct:free",
    "deepseek/deepseek-chat-v3-0324:free"
]

def eski_veriyi_yukle():
    if os.path.exists(DOSYA_ADI):
        try:
            with open(DOSYA_ADI, "r", encoding="utf-8") as f:
                veri = json.load(f)
                # Eski saçma v2 verisini temizle, v3 ile temiz sayfa aç
                if veri.get("motor") != "openrouter_v3":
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

def llm_cagir(prompt):
    url = "https://openrouter.ai/api/v1/chat/completions"
    for model_adi in KALITELI_MODELLER:
        for deneme in range(2):
            try:
                payload = {
                    "model": model_adi,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2
                }
                req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=HEADERS)
                with urllib.request.urlopen(req, timeout=75) as resp:
                    result = json.loads(resp.read().decode("utf-8"))
                    content = result["choices"][0]["message"]["content"]
                    parsed = json_ayikla(content)
                    if parsed and "sorular" in parsed:
                        print(f"  -> Basarili model: {model_adi}")
                        return parsed
            except urllib.error.HTTPError as e:
                print(f"  -> {model_adi} HTTP {e.code} (Deneme {deneme+1})")
                time.sleep(5)
            except Exception as e:
                print(f"  -> {model_adi} hata: {e}")
                time.sleep(3)
    return {}

def soru_kaliteli_mi(soru, cevap, harf):
    if not soru or not cevap or not harf:
        return False
    if not cevap.startswith(harf):
        return False
    if len(cevap) < 3 or len(soru) < 20:
        return False
    
    # Cevap sorunun içinde doğrudan geçiyorsa (Örn: "Adana Demirspor..." -> "ADANA") reddet!
    soru_upper = soru.upper()
    cevap_kok = cevap[:5] if len(cevap) >= 5 else cevap
    if cevap in soru_upper or cevap_kok in soru_upper:
        return False
        
    # "hangi şehirde kurulmuştur", "hangi ildir" gibi basit il-kulüp sorularını engelle
    yasakli_kalip = ["HANGİ ŞEHİRDE KURULMUŞTUR", "HANGİ İLDİR", "HANGİ ŞEHİRDEDİR"]
    if any(k in soru_upper for k in yasakli_kalip):
        return False
        
    return True

def sorulari_denetle(kat_ad, ham_sorular):
    if not ham_sorular:
        return []
    prompt = f"""Sen çok katı bir Türkçe futbol bilgi yarışması editörüsün. "{kat_ad}" kategorisi için yazılan şu soruları denetle:
1. Bilgi hatası olanları SİL (Örn: Fenerbahçe'ye Kara Kartal diyenleri, yanlış kulüp/futbolcu eşleşmelerini kesinlikle sil).
2. Cevabı sorunun içinde gizli olanları SİL (Örn: Soruda "Bursaspor" geçip cevabı "BURSA" olanları sil).
3. Türkçesi bozuk veya anlamsız olanları SİL.
Sadece %100 doğru, kaliteli ve zorlayıcı genel kültür sorularını bırak.
Liste: {json.dumps(ham_sorular, ensure_ascii=False)}
Sadece JSON döndür: {{"sorular": [{{"harf": "A", "soru": "...", "cevap": "..."}}]}}"""
    denetlenmis = llm_cagir(prompt)
    return denetlenmis.get("sorular", ham_sorular)

def kategori_sorulari_uret(kat, haber_ozeti, mevcut_cevaplar):
    gundem_notu = f"Güncel futbol gündemi (ilham için): {haber_ozeti}" if kat["gundem_kullan"] and haber_ozeti else ""
    yasakli_str = ", ".join(list(mevcut_cevaplar)[:40])

    prompt = f"""Sen profesyonel bir TV bilgi yarışması (Passaparola / Parolla) soru yazarısın.
SADECE şu kategoriye ait sorular yaz: {kat['ad']} ({kat['odak']}).
{gundem_notu}

Şu harfler için kaliteli futbol soruları üret: {', '.join(HARFLER)}

İYİ SORU ÖRNEKLERİ (Bu kalitede yaz):
- Harf A: "Fenerbahçe'de 10 numaralı formayla efsaneleşen ve heykeli dikilen Brezilyalı oyun kurucu kimdir?" -> Cevap: "ALEX DE SOUZA"
- Harf B: "Siyah-beyazlı renklere sahip olan ve 'Kara Kartallar' lakabıyla anılan köklü İstanbul kulübü hangisidir?" -> Cevap: "BEŞİKTAŞ"
- Harf F: "Galatasaray'a 2000 yılında UEFA Kupası'nı kazandıran 'İmparator' lakaplı teknik direktör kimdir?" -> Cevap: "FATİH TERİM"
- Harf H: "İpucu 1: 1972 doğumluyum. İpucu 2: Santrfor oynadım. İpucu 3: A Milli formayla 51 gol attım. Ben kimim?" -> Cevap: "HAKAN ŞÜKÜR"

YASAKLAR (BUNLARI YAPARSAN SİSTEM REDDEDER):
1. ASLA "X kulübü hangi şehirde kurulmuştur?" tarzı basit sorular sorma!
2. ASLA cevabı sorunun içinde geçirme!
3. ASLA takım lakaplarını veya tarihlerini karıştırma (Kara Kartal = Beşiktaş, Sarı Kanarya = Fenerbahçe, Aslan = Galatasaray).
4. Cevap MUTLAKA ilgili harfle başlamalı, TAMAMEN BÜYÜK HARF olmalı ve en fazla 2 kelime olmalıdır.
5. Daha önce sorulan şu cevapları kullanma: [{yasakli_str}]

Sadece geçerli JSON döndür:
{{"sorular": [{{"harf": "A", "soru": "Soru metni?", "cevap": "CEVAP"}}]}}"""

    parsed = llm_cagir(prompt)
    ham_liste = parsed.get("sorular", [])
    print(f"  -> Ham uretim: {len(ham_liste)} soru. Hakem denetimi basliyor...")
    onayli = sorulari_denetle(kat["ad"], ham_liste)
    print(f"  -> Hakem onayi: {len(onayli)} soru.")
    return onayli

def main():
    if not OPENROUTER_API_KEY:
        raise ValueError("OPENROUTER_API_KEY bulunamadi!")

    eski_veri = eski_veriyi_yukle()
    haber_ozeti = guncel_haberleri_cek()
    bugun_str = datetime.utcnow().strftime("%Y-%m-%d")

    cikti = {
        "motor": "openrouter_v3",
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
            
            if soru_kaliteli_mi(soru_metni, cevap, harf) and cevap not in mevcut_cevaplar:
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
            time.sleep(3)

    with open(DOSYA_ADI, "w", encoding="utf-8") as f:
        json.dump(cikti, f, ensure_ascii=False, indent=2)
    print("sorular.json basariyla guncellendi.")

if __name__ == "__main__":
    main()
