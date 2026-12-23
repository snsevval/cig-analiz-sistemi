# Sunucuyu güncelleme

Sunucunun terminalinde çalıştır.

## 1. Güncelle

```bash
cd cig-analiz-sistemi
cp backend/sensordb.sqlite ~/sensordb-yedek.sqlite
git fetch origin
git reset --hard origin/main
cp ~/sensordb-yedek.sqlite backend/sensordb.sqlite
sudo docker compose up -d --build
```

Son satır 5–10 dakika sürer. `sudo` şifre sorarsa sunucudaki kullanıcı şifreni yaz; yazarken ekranda görünmez.

## 2. Kontrol et

Terminal yeniden komut beklemeye geçince:

```bash
sudo docker compose ps
```

backend, terrain, dashboard ve proxy satırlarında "Up" yazmalı. Sonra siteyi aç; eski hali görünürse Ctrl+F5 yap.
