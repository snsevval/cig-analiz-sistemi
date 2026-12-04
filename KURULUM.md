# MeteoSens kurulumu (Linux + Tailscale)

Gerekenler: Intel/AMD işlemcili (x86_64) Linux, en az 8 GB RAM, 20 GB boş disk ve internet erişimi.

## 1. Docker ve Tailscale'i kur

Kurulu olanı atlayın.

```bash
curl -fsSL https://get.docker.com | sh
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

`tailscale up` bir giriş bağlantısı verir, tarayıcıda açıp onaylayın.

## 2. Projeyi indir

```bash
sudo apt install -y git
git clone https://github.com/snsevval/cig-analiz-sistemi.git meteosens
cd meteosens
```

Depo gizliyse GitHub kullanıcı adı ve şifre sorar. Şifre yerine erişim anahtarı (token) girin: GitHub'da Settings → Developer settings → Personal access tokens → Fine-grained tokens. Yalnızca bu depoyu seçip **Contents: Read-only** izni yeterlidir.

## 3. API anahtarlarını gir ve başlat

Anahtarlar güvenlik için depoda yoktur. Bu iki dosyayı `docker compose` komutundan **önce** oluşturun:

```bash
cp backend/.env.example backend/.env
cp dashboard/.env.example dashboard/.env.local
nano backend/.env            # OPENAI_API_KEY= satırını doldurun
nano dashboard/.env.local    # NEXT_PUBLIC_MAPTILER_KEY= satırını doldurun
sudo docker compose up -d --build
```

`nano` içinde kaydetmek için Ctrl+O ve Enter, çıkmak için Ctrl+X.

İlk kurulum internet hızına göre 10–20 dakika sürer. Makine yeniden başlasa da sistem kendiliğinden açılır.

## 4. Tailscale ağına aç

```bash
sudo tailscale serve --bg 8080
```

Komut sistemin adresini yazar: `https://LINUX-ADI.….ts.net`. İlk kullanımda bir onay bağlantısı çıkarsa açıp onaylayın.

Adres yalnızca Tailscale ağınızdaki cihazlarda açılır. Giriş ekranı şifre sormadığı için ağdaki herkes sistemi kullanabilir.

## Sık kullanılan komutlar

`meteosens` klasöründe çalıştırın.

| İş | Komut |
|---|---|
| Çalışıyor mu? | `sudo docker compose ps` |
| Hata kayıtları | `sudo docker compose logs --tail 100 backend` |
| Durdur | `sudo docker compose down` |
| Yeniden başlat | `sudo docker compose up -d` |
| Güncelle | `git pull && sudo docker compose up -d --build` |

`docker compose down -v` kullanmayın: simülasyonları ve raporları siler.

## Sorun olursa

- **Simülasyon, harita veya rapor çalışmıyor:** Makineden ve kullanıcıların bilgisayarından şu adreslere erişim açık olmalı: `power.larc.nasa.gov`, `archive-api.open-meteo.com`, `api.opentopodata.org`, `api.maptiler.com`, `api.openai.com`.
- **Adres açılmıyor:** Kullanıcının cihazında Tailscale'in açık olduğunu ve `sudo tailscale serve status` çıktısında adresin göründüğünü kontrol edin.
