beJTQ0DrZNa07rLiLiTfdFRbLcUiZayaMshetGaf7eV9V6GF4DhN1gJYSLXCLDVUzyNcClLtTtT3BlbkFJ9FaK69u8PV8VrtlF0tNZhetLAUP0Ovgs9V8Jpjeksq2RjdyLdmETDRwJTK9m2YM2tbKz7kyt0A
sudo docker compose up -d --build && sudo docker compose restart backend
GA6HomHWvLzAgs7fqZLc

NEXT_PUBLIC_MAPTILER_KEY

https://meteosens-backend-production.up.railway.app
# Çığ Analiz Sistemi

Hava verisi, SNOWPACK kar simülasyonu ve arazi eğimiyle çığ riskini hesaplayan web sistemi.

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

Durdurma, güncelleme ve sorun giderme için [KURULUM.md](KURULUM.md) dosyasına bakın.
