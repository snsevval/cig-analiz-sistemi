"""
NIViz Automation - PRO dosyasını görselleştir ve screenshot al
"""
from playwright.async_api import async_playwright
from pathlib import Path
import asyncio


async def capture_niviz_screenshot(
    pro_file_path: str,
    output_screenshot_path: str,
    wait_time: int = 10
) -> bool:
    """
    NIViz'de PRO dosyasını yükle ve screenshot al
    
    Args:
        pro_file_path: PRO dosyasının tam yolu
        output_screenshot_path: Screenshot'un kaydedileceği yer
        wait_time: Grafik render için bekleme süresi (saniye)
    
    Returns:
        bool: Başarılı mı?
    """
    try:
        async with async_playwright() as p:
            print(f"🚀 NIViz automation başlatılıyor...")
            
            # 1. Browser başlat (headless mode)
            browser = await p.chromium.launch(
                headless=True,  # Arka planda çalışsın
                args=['--no-sandbox', '--disable-setuid-sandbox']
            )
            
            # 2. Yeni sayfa aç (Full HD çözünürlük)
            page = await browser.new_page(
                viewport={'width': 1920, 'height': 1080}
            )
            
            print(f"📡 NIViz yükleniyor: https://run.niviz.org/")
            
            # 3. NIViz'i aç
            await page.goto('https://run.niviz.org/', wait_until='networkidle')
            
            print(f"🖱️ 'File' menüsüne tıklanıyor...")
            
            # 4. "File" menüsüne tıkla
            await page.click('text=File')
            
            # 5. Kısa bekle (menü animasyonu için)
            await page.wait_for_timeout(500)
            
            # 6. "Open profile" seçeneğine tıkla
            print(f"📂 'Open profile' seçeneğine tıklanıyor...")
            await page.click('text=Open profile')
            
            print(f"📂 PRO dosyası yükleniyor: {pro_file_path}")
            
            # 7. Dosya seçiciyi bekle ve PRO dosyasını yükle
            try:
                # Yöntem 1: File chooser dialog (klasik)
                async with page.expect_file_chooser(timeout=5000) as fc_info:
                    file_chooser = await fc_info.value
                    await file_chooser.set_files(pro_file_path)
                    print(f"✅ Dosya yüklendi (File Chooser)")
            except:
                print(f"⚠️ File chooser bulunamadı, input elementi deneniyor...")
                
                # Yöntem 2: Hidden file input elementi
                try:
                    file_input = await page.wait_for_selector('input[type="file"]', timeout=3000)
                    await file_input.set_input_files(pro_file_path)
                    print(f"✅ Dosya yüklendi (Input Element)")
                except:
                    print(f"❌ Dosya yükleme yöntemi bulunamadı!")
                    raise Exception("Cannot upload file to NIViz")
            
            print(f"⏳ Grafik render ediliyor... ({wait_time} saniye bekleniyor)")
            
            # 7. Grafiğin yüklenmesini bekle
            # NIViz'in canvas veya svg elementi yüklenmesini bekle
            try:
                # Canvas veya grafik elementi yüklenene kadar bekle
                await page.wait_for_selector('canvas, svg', timeout=wait_time * 1000)
                print(f"✅ Grafik yüklendi!")
            except:
                print(f"⚠️ Grafik elementi bulunamadı, yine de devam ediliyor...")
            
            # Ekstra bekleme (animasyon vs. için)
            await page.wait_for_timeout(2000)
            
            print(f"📸 Screenshot alınıyor...")
            
            # 8. Full page screenshot al
            await page.screenshot(
                path=output_screenshot_path,
                full_page=True
            )
            
            print(f"✅ Screenshot kaydedildi: {output_screenshot_path}")
            
            # 9. Browser'ı kapat
            await browser.close()
            
            return True
            
    except Exception as e:
        print(f"❌ NIViz automation hatası: {e}")
        return False


async def test_niviz_automation():
    """
    Test fonksiyonu - örnek kullanım
    """
    pro_file = "output2/external_sim_1765535879.pro"
    screenshot_output = "output2/niviz_screenshot_test.png"
    
    if not Path(pro_file).exists():
        print(f"❌ PRO dosyası bulunamadı: {pro_file}")
        return
    
    success = await capture_niviz_screenshot(
        pro_file_path=pro_file,
        output_screenshot_path=screenshot_output,
        wait_time=10
    )
    
    if success:
        print(f"🎉 Test başarılı! Screenshot: {screenshot_output}")
    else:
        print(f"❌ Test başarısız!")


if __name__ == "__main__":
    # Test çalıştır
    asyncio.run(test_niviz_automation())