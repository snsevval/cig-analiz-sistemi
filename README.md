# Çığ Analiz Sistemi

Hava verisi, SNOWPACK kar modeli ve arazi eğimiyle bir yamacın çığ riskini gün gün hesaplayan web sistemi. Haritadan bir istasyon seçilir, 3D arazide çığa elverişli yamaçlar bulunur, kar örtüsü saat saat modellenir ve sonuç grafiklerle, PDF raporla ve 3D çığ simülasyonuyla sunulur.

![Ana sayfa](docs/ekran/home.jpg)

## Kullanım akışı

1. **İstasyon ve tarih seç.** Haritadan bir istasyon ya da istediğin bir koordinat.
2. **Yamacı seç.** 3D arazide çevredeki dik yamaçlar eğim ve bakılarıyla listelenir.
3. **Kar modelini çalıştır.** Hava verisi indirilir, SNOWPACK kar örtüsünü saat saat hesaplar.
4. **Riski incele.** Günlük risk skoru, kar katmanları, zayıf tabaka uyarıları.
5. **Rapor al.** Seçilen kritik gün için PDF rapor.
6. **Simüle et.** Aynı arazide çığın nereye akacağını 3D olarak gör, bariyer dene.

Örnek ekranlar Bitlis - Dideban istasyonu ve 27.12.2020 – 12.02.2021 dönemi içindir.

---

## Sayfalar

### İstasyon ve tarih seçimi

![İstasyon seçimi](docs/ekran/analytics.jpg)

Haritada sistemde kayıtlı istasyonlar görünür. Bir istasyona tıklayınca sağdaki panelde konumu, yüksekliği ve saat dilimi çıkar. Altta analiz edilecek dönem seçilir; **7 / 30 / 90 gün** düğmeleri hızlı seçim yapar.

**Harici API** açılırsa istasyon yerine elle girilen herhangi bir enlem-boylam analiz edilir.

**Analizi başlat** seçilen nokta için 3D risk tarayıcısını açar.

### 3D risk tarayıcısı

![3D risk tarayıcısı](docs/ekran/scanner_zone.jpg)

Seçilen noktanın çevresindeki arazi uydu görüntüsüyle 3D açılır. Sistem çevredeki yamaçları tarar ve her birini bir kartla gösterir: **eğim**, **bakı (yön)** ve koordinat. Çığlar en sık 30–45° eğimli yamaçlarda başladığı için yamaç seçerken bu aralık esas alınır.

- Karta tıklayınca kamera o yamaca, yamacın karşısından bakacak şekilde döner ve bölge haritada işaretlenir.
- **← / →** araziyi döndürür, **↑ / ↓** bakış açısını eğer; sağ üstteki düğme 360° otomatik döndürmeyi açar.
- **Devam** ile yamaç onaylanır, ardından analiz türü seçilir:

![Analiz türü](docs/ekran/analysis_type.jpg)

### Hava durumu analizi

![Hava durumu analizi](docs/ekran/weather.jpg)

Seçilen yamaç ve dönem için saatlik hava verisi (Open-Meteo): ortalama sıcaklık, nem, rüzgâr hızı ve en yüksek sıcaklık özetleri; sıcaklık, nem ve basınç zaman serileri ve rüzgâr gülü. En altta tüm kayıtların aranabilir tablosu vardır, **CSV indir** ile dışarı alınabilir.

### SNOWPACK kar modeli

![SNOWPACK çalışırken](docs/ekran/snow_progress.jpg)

Kar örtüsü, İsviçre SLF'nin [SNOWPACK](https://snowpack.slf.ch/) modeliyle üç adımda hesaplanır:

1. **SMET dosyası oluştur.** NASA POWER'dan saatlik hava verisi indirilir (eksik saatler Open-Meteo ile tamamlanır) ve SNOWPACK'in okuduğu SMET biçimine çevrilir. Dosya ayrıca bilgisayara indirilir.
2. **SNOWPACK modelle.** Model kar örtüsünü katman katman, saat saat hesaplar. Pencerede modelin o an hangi tarihi hesapladığı ve gerçek ilerleme yüzdesi görünür.
3. **NiViz ile görselleştir.** Sonuç (PRO dosyası) indirilir ve SLF'nin [NiViz](https://run.niviz.org) görüntüleyicisi açılır; dosya oraya yüklenerek kar profili incelenebilir.

Bitince **Risk analizine geç** ile risk sayfasına geçilir.

### Risk analizi

![Risk analizi](docs/ekran/risk_top.jpg)

Üstteki kutuda bölge, koordinat, dönem, eğim ve bakı yer alır. Kalıcı zayıf katman uyarısı olan gün varsa burada belirtilir. **Simülasyon** ve **Rapor** düğmeleri de bu kutudadır.

İlk grafik riskin üç parçasını birlikte gösterir:

- **S (kar örtüsü):** SNOWPACK çıktısından zayıf tabaka ve levha (slab) yapısı.
- **M (meteoroloji):** yeni kar yükü, rüzgârla taşınan kar, yağmur ve ısınma.
- **R (nihai risk):** 0–100 arası risk skoru.

Altında S ve M'nin alt bileşenleri, günlük risk skoru, kar derinliği, sıcaklık, rüzgâr hızı, 24 saatlik kar değişimi ve risk bileşenlerinin dağılımı ayrı grafiklerdedir. Grafiklerin üzerinde gezinince o saatin değerleri, risk seviyesine göre renklenen bir kutuda görünür.

En altta kar örtüsünün katman yapısı NiViz'e benzer biçimde çizilir: her sütun bir zaman adımı, renkler kar tanesi türleri. Zayıf tabakalar ve levhalar işaretlenir, katmanın üzerine gelince ayrıntısı çıkar.

![Kar örtüsü katman yapısı](docs/ekran/risk_layers.jpg)

#### PDF rapor

**Rapor** düğmesi riskin yüksek olduğu günleri listeler; seçilen gün için PDF rapor hazırlanır. Raporda rapor bilgileri, yapay zekâ (OpenAI) ile yazılmış özet, kritik saatler, veriden çizilmiş grafikler, kritik saat analizleri ve yöntem notları bulunur. PDF salt okunurdur.

### Çığ simülasyonu

![Çığ simülasyonu](docs/ekran/sim_heat.jpg)

Seçilen konumun arazisi (yükseklik modeli) 3D açılır; araziye tıklanan yere kar bırakılır ve çığın akışı fiziksel bir modelle gerçek zamanlı hesaplanır. Kar, eğim ve sürtünmeye göre hızlanır, yavaşlar ve durur. Akan kar, kopan kar parçacıklarıyla gösterilir.

- **Kar yükü:** bırakılan kar kalınlığı (Düşük 1 m, Orta 2 m, Yüksek 4 m).
- **Hız:** 1× gerçek zaman, 3× veya 10×.
- **Heatmap:** çığın geçtiği alanı ve ulaştığı en büyük kar yüksekliğini renkle gösterir.
- **Bariyer:** uzunluğu, yüksekliği ve yönü seçilen bir set araziye yerleştirilir; kar bariyerin üzerinden ancak bariyerden yüksekse geçer.
- **TIF** düğmesiyle kendi yükseklik modelini (GeoTIFF) yükleyebilirsin.

Üst çubukta toplam kar hacmi ve en yüksek akış hızı görünür. Akış durunca simülasyon kendiliğinden biter.

![Çığ akarken](docs/ekran/sim_flow.jpg)

### İstasyon planlayıcı

![İstasyon planlayıcı](docs/ekran/planner_picks.jpg)

Yeni bir ölçüm istasyonu için yer seçmeye yardım eder. Haritada bir yere tıklayınca çevresindeki 20 × 20 km'lik alan taranır:

- Alan, gölgeli bir yükseklik haritası olarak boyanır; sağ altta renk ölçeği vardır.
- Bölgedeki en yüksek beş tepe numaralanır (birbirine en az 2 km uzak). Tepenin üzerine gelince yüksekliği ve eğimi görünür.
- Karenin içinde başka bir yere tıklayınca o nokta yeni merkez olur.
- Sağdaki 3D görünümde araziye tıklanan her noktanın enlem, boylam, yükseklik, eğim ve bakısı sol altta listelenir.

Yükseklik ve eğim MapTiler arazi verisinden (yaklaşık 30 m çözünürlük) hesaplanır.

### Rehber

![Rehber](docs/ekran/guide.jpg)

Sol alttaki **?** düğmesi rehberi açar. Rehber bir görev seçtirir (ekranı tanı, çığ riski analizi, 3D çığ simülasyonu, istasyon planlayıcı) ve adım adım ilgili düğmeleri gösterir. Kullanıcı bir adımı kendisi yaptığında rehber bunu fark edip ilerler; kapatılınca kaldığı yerden devam eder.

---

## Risk algoritması (V4)

Risk skoru, Türkiye'de yaşanmış 30 çığ olayı (1992–2026) üzerinde denenerek ayarlanan V4 algoritmasıyla hesaplanır. Dört meteorolojik tetikleyiciye bakar:

| Tetikleyici | Ölçüt |
|---|---|
| Yeni kar yükü | Son 72 saatte ≥ 30 cm veya son 24 saatte ≥ 20 cm (+1 °C altındaki yağış kar sayılır, 1 mm ≈ 1 cm). Soğuk havada yük daha yavaş söner. |
| Rüzgâr | Son 48 saatin en az 12 saatinde ≥ 7 m/s rüzgâr (taşınacak taze kar varsa) |
| Yağmur | Son 48 saatte kar üstüne ≥ 10 mm yağmur |
| Isınma | Soğuk dönemden sonra 48 saatte ≥ 30 °C·saat pozitif sıcaklık |

Tetikleyiciler birleştirilip 0–100 arası skora çevrilir; yerde en az 20 cm kar yoksa risk sıfırdır. Hava verisinin sıcaklığı, nokta ile hava ızgarası arasındaki yükseklik farkına göre düzeltilir.

**Kalıcı zayıf katman uyarısı** skora katılmaz, ayrı gösterilir: SNOWPACK'te zayıf tabaka varsa, kararlılık göstergesi (SK38) 1'in altındaysa ve son 14 günde soğuk dönem olduysa verilir. Bu durumda yeni kar olmasa da yamaçta insan tetiklemesiyle çığ olabilir.

**Test sonucu** (ERA5 hava verisiyle): 30 çığın 14'ünde çığ anında skor 80 ve üstündeydi; çığdan 0–2 gün önceki uyarılar da sayılınca 16/30. Tipik 40 günlük bir dönemde ortanca 4 gün kritik çıkar, yani skor kışın tamamında yüksek kalmaz.

## Veri kaynakları

| Kaynak | Kullanıldığı yer |
|---|---|
| [NASA POWER](https://power.larc.nasa.gov) | Kar modeli ve risk için saatlik hava verisi |
| [Open-Meteo](https://open-meteo.com) | Hava durumu sayfası; NASA verisindeki boşlukların tamamlanması |
| [SNOWPACK](https://snowpack.slf.ch/) (SLF) | Kar örtüsü modeli |
| [MapTiler](https://www.maptiler.com) | Haritalar, uydu görüntüsü, 3D arazi |
| SRTM yükseklik modeli | Eğim, bakı ve simülasyon arazisi (`backend/data/*.tif`) |
| OpenAI | PDF rapordaki özet metinleri |

## Proje yapısı

```
backend/     FastAPI sunucusu: hava verisi, SNOWPACK, risk algoritması, PDF rapor, 3D arazi servisi
dashboard/   Next.js arayüzü
docker-compose.yml, Caddyfile   Tek adresten çalışan Docker kurulumu
```

## Linux'a kurulum

Terminali açın. Komutları sırayla yapıştırın (Ctrl+Shift+V) ve her birinin bitmesini bekleyin.

**1. Programları kurun**

```bash
sudo apt update && sudo apt install -y git curl
```
```bash
curl -fsSL https://get.docker.com | sh
```
```bash
curl -fsSL https://tailscale.com/install.sh | sh
```

**2. Tailscale'e girin.** Çıkan linki tarayıcıda açıp size verilen hesapla giriş yapın.

```bash
sudo tailscale up
```

**3. Projeyi indirin**

```bash
git clone https://github.com/snsevval/cig-analiz-sistemi.git
```
```bash
cd cig-analiz-sistemi
```

**4. Anahtarları girin.** `...` yerine kendi anahtarınızı yazın. Anahtarları bu depoya yüklemeyin.

```bash
echo 'OPENAI_API_KEY=...' > backend/.env
```
```bash
echo 'NEXT_PUBLIC_MAPTILER_KEY=...' > dashboard/.env.local
```

**5. Başlatın.** İlk sefer 10–20 dakika sürebilir.

```bash
sudo docker compose up -d --build
```

Bitince aynı bilgisayarda http://localhost:8080 adresini açın.

**6. Tailscale ağına açın.** Komutun yazdığı `https://...ts.net` adresi sistemin adresidir.

```bash
sudo tailscale serve --bg 8080
```

Kurulu bir sunucuyu güncellemek için [GUNCELLEME.md](GUNCELLEME.md), durdurma ve sorun giderme için [KURULUM.md](KURULUM.md) dosyasına bakın.
