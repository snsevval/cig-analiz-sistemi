"""
🤖 AGENT 1: IMAGE PROCESSING AGENT
Görsel işleme, kırpma ve kalite iyileştirme uzmanı
"""

import logging
from pathlib import Path
from PIL import Image, ImageEnhance
from datetime import datetime
from typing import Dict

logger = logging.getLogger(__name__)


class ImageProcessingAgent:
    """NIViz screenshot'unu Timeline ve Profile'a ayıran ve iyileştiren agent"""
    
    def __init__(self, output_dir: Path):
        self.name = "ImageAgent"
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"✅ {self.name} initialized")
    
    def process_screenshot(self, screenshot_path: str, simulation_id: str) -> Dict[str, str]:
        """
        NIViz screenshot'unu Timeline ve Profile'a ayır
        
        Args:
            screenshot_path: Tam NIViz screenshot'u
            simulation_id: Simülasyon ID'si
            
        Returns:
            {
                "timeline": "path/to/timeline.png",
                "profile": "path/to/profile.png",
                "original": "path/to/original.png",
                "resolution": "1920x1080",
                "dpi": 300
            }
        """
        logger.info(f"🖼️ [{self.name}] Processing screenshot: {screenshot_path}")
        
        try:
            # Görseli aç
            img = Image.open(screenshot_path)
            width, height = img.size
            logger.info(f"📏 Original size: {width}x{height}")
            
            # Üst/alt/yan saçakları kes
            crop_top = 80      # Üst menü
            crop_bottom = 50   # Alt boşluk
            crop_left = 30     # Sol boşluk
            crop_right = 30    # Sağ boşluk
            
            clean_img = img.crop((
                crop_left,
                crop_top,
                width - crop_right,
                height - crop_bottom
            ))
            
            clean_width, clean_height = clean_img.size
            logger.info(f"✂️ Cropped size: {clean_width}x{clean_height}")
            
            # Ortadan böl (Timeline | Profile)
            mid_point = clean_width // 2
            
            # Sol: Timeline
            timeline_img = clean_img.crop((0, 0, mid_point, clean_height))
            timeline_img = self._enhance_image(timeline_img)
            
            # Sağ: Profile
            profile_img = clean_img.crop((mid_point, 0, clean_width, clean_height))
            profile_img = self._enhance_image(profile_img)
            
            # Kaydet (300 DPI)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            timeline_path = self.output_dir / f"timeline_{simulation_id}_{timestamp}.png"
            profile_path = self.output_dir / f"profile_{simulation_id}_{timestamp}.png"
            original_path = self.output_dir / f"original_{simulation_id}_{timestamp}.png"
            
            timeline_img.save(str(timeline_path), dpi=(300, 300), quality=95)
            profile_img.save(str(profile_path), dpi=(300, 300), quality=95)
            clean_img.save(str(original_path), dpi=(300, 300), quality=95)
            
            logger.info(f"✅ Timeline saved: {timeline_path.name} ({timeline_img.size[0]}x{timeline_img.size[1]})")
            logger.info(f"✅ Profile saved: {profile_path.name} ({profile_img.size[0]}x{profile_img.size[1]})")
            
            return {
                "timeline": str(timeline_path),
                "profile": str(profile_path),
                "original": str(original_path),
                "resolution": f"{clean_width}x{clean_height}",
                "dpi": 300,
                "timeline_size": f"{timeline_img.size[0]}x{timeline_img.size[1]}",
                "profile_size": f"{profile_img.size[0]}x{profile_img.size[1]}"
            }
            
        except Exception as e:
            logger.error(f"❌ [{self.name}] Error: {e}")
            raise Exception(f"Image processing failed: {e}")
    
    def _enhance_image(self, img: Image.Image) -> Image.Image:
        """
        Görsel kalitesini artır
        - Keskinlik (Sharpness)
        - Kontrast (Contrast)
        - Parlaklık (Brightness)
        """
        # Keskinlik artır
        enhancer = ImageEnhance.Sharpness(img)
        img = enhancer.enhance(2.0)
        
        # Kontrast artır
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.3)
        
        # Parlaklık hafif artır
        enhancer = ImageEnhance.Brightness(img)
        img = enhancer.enhance(1.05)
        
        return img
    
    def crop_for_pdf(self, img_path: str, crop_type: str = "timeline") -> str:
        """
        PDF için ekstra kırpma (gereksiz boşlukları sil)
        
        Args:
            img_path: Timeline veya Profile path
            crop_type: "timeline" veya "profile"
        """
        try:
            img = Image.open(img_path)
            width, height = img.size
            
            if crop_type == "timeline":
                # Timeline: üst %12, alt %5 kes
                crop_top = int(height * 0.12)
                crop_bottom = int(height * 0.95)
                cropped = img.crop((0, crop_top, width, crop_bottom))
                
            elif crop_type == "profile":
                # Profile: sol %22, üst %8, alt %5 kes
                crop_left = int(width * 0.22)
                crop_top = int(height * 0.08)
                crop_right = int(width * 0.98)
                crop_bottom = int(height * 0.95)
                cropped = img.crop((crop_left, crop_top, crop_right, crop_bottom))
            
            else:
                return img_path
            
            # Üzerine yaz
            cropped.save(img_path, dpi=(300, 300), quality=95)
            logger.info(f"✂️ PDF crop applied: {crop_type}")
            
            return img_path
            
        except Exception as e:
            logger.error(f"❌ PDF crop error: {e}")
            return img_path