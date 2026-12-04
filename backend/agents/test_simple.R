library(sarp.snowprofile)
cat('R çalışıyor!\n')
cat('Test PRO okuma...\n')

pro_file <- 'C:/Users/sevval/Desktop/TUBITAK/meteosens-project/backend/output2/external_sim_1766751866.pro'

if (file.exists(pro_file)) {
  cat('✅ Dosya bulundu!\n')
  cat('Dosya boyutu:', file.size(pro_file), 'bytes\n')
  
  profiles <- snowprofilePro(pro_file)
  cat('✅ PRO okundu!\n')
  cat('Profil sayısı:', length(profiles), '\n')
} else {
  cat('❌ Dosya bulunamadı!\n')
}
