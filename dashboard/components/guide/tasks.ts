// Rehber görevleri. Her adım bir öğeyi aydınlatır ve ne yapılacağını yazar.
// Kullanıcı aydınlık yere tıklar; "done" doğru olunca rehber kendiliğinden ilerler.
import { byText, findText, first, onPage, widen } from './dom'
import type { Answers } from './answers'

export interface Step {
  title: string
  /** <b>kalın</b> kullanılabilir */
  text: string
  /** Aydınlatılacak öğe; yoksa ekran tümüyle kararır, kart ortada durur */
  find?: () => Element | null
  /** Doğru olunca sonraki adıma geçilir */
  done?: () => boolean
  /** Doğruysa adım atlanır (ör. kullanıcı zaten o sayfadaysa) */
  skip?: () => boolean
  /** Yalnız bu koşul doğruysa gösterilir (kullanıcının önceki cevaplarına göre) */
  when?: (a: Answers) => boolean
  /** Bu değer adıma girildiğindeki halinden farklılaşınca adım tamamlanmış sayılır (ör. seçili istasyon) */
  watch?: () => string
  /** Doğru olunca kullanıcı bu adımı zaten yapıyor demektir; rehber önceki adımlardan buraya atlar */
  reached?: () => boolean
  /** Bilgi adımı: İleri düğmesiyle geçilir */
  next?: boolean
  /** İleri düğmesinin yazısı */
  nextLabel?: string
  /** İleri düğmesi yalnız bu doğruysa çıkar (ör. kullanıcı bir bölge seçmiş olmalı) */
  ready?: () => boolean
  /** ready yanlışken gösterilen uyarı */
  readyHint?: string
  /** Serbest adım: ekran kararmaz, kart köşeye çekilir; kullanıcı sayfayı rahatça kullanır */
  free?: boolean
  /** Seçenekli soru: cevap answers[key] olarak saklanır, sonraki adımlar ona göre değişir */
  choices?: { key: string; options: { value: string; label: string; desc?: string }[] }
  /** Sayfaya götüren düğme */
  open?: { label: string; href: () => string }
}

export interface Task {
  id: string
  title: string
  steps: Step[]
}

/* ---------- sayfadaki öğeler ---------- */
const panelCard = (title: RegExp) => widen(byText('span, p', title), 320)
const apiToggle = () => panelCard(/^Harici API$/)
const apiOn = () => !!apiToggle()?.querySelector('input[type="checkbox"]:checked')
const startButton = () => byText('button', /ANALİZİ BAŞLAT/)
const apiDialogButton = () => byText('button', /^(DEVAM ET|YÜKLENİYOR)/)
// Merkez kartının yazısı "M" rozetiyle başlar ("MMerkez…"); kart dizisi onun kapsayıcısıdır
const centerCard = () => byText('div[style*="width: 178px"]', /^M?\s*Merkez/)
const zoneStrip = () => centerCard()?.parentElement ?? null
const selectButton = () => byText('button', /^Devam\s*→$/)
const rotateButton = () => first('button[aria-label="Otomatik döndürme"]')
const reportButton = () => byText('button', /^(Rapor|Oluşturuluyor)$/)
const daySelector = () => findText(/HANGİ GÜN İÇİN RAPOR/)
const simSection = (title: RegExp) => byText('p', title)?.parentElement ?? null
const terrainLoaded = () => !!findText(/Arazi yuklendi/)

/** Şu anki adresteki konum; yoksa Bahçesaray (yükseklik dosyasının kapsadığı bölge) */
const simulationHref = () => {
  const q = new URLSearchParams(location.search)
  const lat = q.get('selectedLat') ?? q.get('lat') ?? '38.133'
  const lon = q.get('selectedLon') ?? q.get('lon') ?? '42.812'
  return `/analytics/simulation?lat=${lat}&lon=${lon}`
}

/* ---------- görevlerin ortak adımları ---------- */
const openStations: Step = {
  title: 'İstasyon ekranını aç',
  text: 'Analizler istasyon ekranından başlar. Aydınlık yere tıkla ya da aşağıdaki düğmeyle aç.',
  find: () => byText('a', /İstasyon Seç/),
  skip: () => onPage('/analytics'),
  done: () => onPage('/analytics'),
  open: { label: 'İstasyon ekranını aç', href: () => '/analytics' },
}

const isApi = (a: Answers) => a.source === 'api'

/** Konum nasıl seçilecek? Cevaba göre istasyon ya da Harici API adımları gösterilir. */
const chooseStationAndDates: Step[] = [
  {
    title: 'Konumu nasıl seçeceksin?',
    text: 'Analiz bir konum için yapılır. Hangisiyle devam etmek istersin?',
    choices: {
      key: 'source',
      options: [
        { value: 'default', label: 'Hazır istasyon', desc: 'Seçili gelen istasyonla devam et.' },
        { value: 'map', label: 'Haritadan istasyon seç', desc: 'Haritadaki istasyon noktalarından birini seç.' },
        { value: 'api', label: 'Kendi konumum (Harici API)', desc: 'Enlem ve boylamı kendin yaz; hava verisi internetten çekilir.' },
      ],
    },
  },
  // Harici API açık kalmışsa istasyonla devam edilemez
  {
    title: 'Harici API\'yi kapat',
    text: 'İstasyonla devam etmek için sağdaki <b>Harici API</b> anahtarını kapat.',
    when: a => !isApi(a),
    skip: () => !apiOn(),
    find: apiToggle,
    done: () => !apiOn(),
  },
  {
    title: 'Haritadan istasyon seç',
    text: 'Haritadaki istasyon noktalarından birine tıkla; adı ve yüksekliği sağdaki <b>Seçili İstasyon</b> kutusunda görünür.',
    when: a => a.source === 'map',
    find: () => first('.leaflet-container'),
    free: true,
    watch: () => panelCard(/^Seçili İstasyon$/)?.innerText ?? '',
  },
  {
    title: 'Seçili istasyon',
    text: 'Analiz bu istasyon için yapılacak: adı, konumu ve yüksekliği burada.',
    when: a => !isApi(a),
    find: () => panelCard(/^Seçili İstasyon$/),
    next: true,
  },
  {
    title: 'Harici API\'yi aç',
    text: 'Sağdaki <b>Harici API</b> anahtarına tıklayıp aç. Analiz başlarken enlem ve boylamı soracak.',
    when: isApi,
    find: apiToggle,
    done: apiOn,
  },
  {
    title: 'Tarih aralığını seç',
    text: 'Başlangıç ve bitiş tarihini seç. <b>7 / 30 / 90 GÜN</b> son günleri seçer. Kar örtüsü kış boyunca biriktiği için Kasım başından başlamak sonucu iyileştirir. Seçince <b>İleri</b>\'ye bas ya da doğrudan <b>ANALİZİ BAŞLAT</b>\'a tıkla.',
    find: () => panelCard(/^Tarih Aralığı$/),
    next: true,
  },
  {
    title: 'Analizi başlat',
    text: '<b>ANALİZİ BAŞLAT</b>\'a tıkla.',
    find: startButton,
    done: () => !!apiDialogButton() || onPage('/analytics/risk-scanner'),
  },
  {
    title: 'Konumu yaz',
    text: 'Enlem ve boylamı yazıp <b>DEVAM ET</b>\'e bas. Örneğin Bahçesaray için 38.1266 ve 42.8059.',
    when: isApi,
    find: () => widen(apiDialogButton(), 360),
    done: () => onPage('/analytics/risk-scanner'),
  },
  {
    title: 'Arazi taranıyor',
    text: 'Seçilen noktanın çevresindeki 3D arazi yükleniyor ve en dik yamaçlar aranıyor. Birkaç saniye sürer.',
    done: () => !!zoneStrip(),
  },
]

/** 3D haritayı tanıtır, sonra kullanıcıya incelemesi ve seçmesi için zaman verir */
const exploreTerrain = (pickText: string): Step[] => [
  {
    title: '3D arazi',
    text: 'Seçtiğin noktanın çevresi üç boyutlu. <b>Kırmızı nokta</b> seçtiğin konum.<br/>• <b>Sürükle</b>: haritayı kaydır<br/>• <b>Sağ tık + sürükle</b>: döndür ve eğ<br/>• <b>Fare tekerleği</b>: yakınlaştır / uzaklaştır<br/>• <b>← / →</b> tuşları: 15° sola / sağa döndür<br/>• <b>↑ / ↓</b> tuşları: eğ (ufka doğru / yukarıdan bakış)<br/>Biraz dene, sonra <b>İleri</b>\'ye bas.',
    free: true,
    next: true,
  },
  {
    title: '360° döndürme',
    text: 'Sağ üstteki aydınlık düğme araziyi kendi kendine 360° döndürür. <b>Düğmeye bas</b>: dönüş açılır ya da kapanır, ekran da aydınlanır. Tüm yamaçları her yönden görmek için kullan; klavyeyle ya da fareyle döndürünce kendiliğinden durur.',
    find: rotateButton,
    next: true,
    watch: () => rotateButton()?.innerHTML ?? '',
  },
  {
    title: 'Bölge kartları',
    text: '<b>Merkez</b> seçtiğin noktanın kendisi; diğer kartlar çevrede bulunan en dik yamaçlar. Her kartta <b>eğim</b>, yamacın baktığı <b>yön</b> ve konumu yazar. Çığ riski yalnız <b>25°–40°</b> eğimde hesaplanır. Kenarlardaki oklarla diğer kartlara geçersin.',
    find: zoneStrip,
    next: true,
  },
  {
    title: 'İncele ve seç',
    text: pickText,
    find: zoneStrip,
    free: true,
    next: true,
    nextLabel: 'Seçtim',
    ready: () => !!selectButton(),
    reached: () => !!selectButton(),
    readyHint: 'Önce bir kart seç.',
  },
  {
    title: 'Seçimi doğrula',
    text: 'Sağdaki <b>Devam →</b> düğmesine tıkla. Eğim 25°–40° dışındaysa uyarı çıkar; o zaman başka bir kart seç.',
    find: selectButton,
    done: () => !!findText(/Analiz Noktasını Onayla/),
  },
]

const confirmPoint = (type: RegExp, typeName: string, nextPage: string): Step[] => [
  {
    title: 'Onayla',
    text: 'Seçilen noktanın eğimini ve yönünü kontrol edip <b>Onayla</b>\'ya tıkla.',
    find: () => byText('button', /^Onayla$/),
    done: () => !!byText('button', type),
  },
  {
    title: 'Analiz türünü seç',
    text: `<b>${typeName}</b>'ne tıkla.`,
    find: () => byText('button', type),
    done: () => onPage(nextPage),
  },
]

/* ---------- görevler ---------- */
export const TASKS: Task[] = [
  {
    id: 'intro',
    title: 'Ekranı tanı',
    steps: [
      {
        title: 'Hoş geldin',
        text: 'Bu rehber sistemi adım adım tanıtır. Aydınlık yere tıklarsın, rehber kendiliğinden ilerler. <b>×</b> rehberi duraklatır; köşedeki <b>?</b> ile kaldığın yerden devam edersin.',
        next: true,
      },
      openStations,
      {
        title: 'İstasyon haritası',
        text: 'Haritadaki noktalar ölçüm istasyonları. Birine tıklayınca seçilir, bilgileri sağdaki panelde görünür.',
        find: () => first('.leaflet-container'),
        next: true,
      },
      {
        title: 'Seçili istasyon',
        text: 'Seçtiğin istasyonun konumu ve yüksekliği.',
        find: () => panelCard(/^Seçili İstasyon$/),
        next: true,
      },
      {
        title: 'Harici API',
        text: 'Listede olmayan bir yer için bunu aç. Analiz başlarken enlem ve boylam sorulur, hava verisi internetten çekilir.',
        find: apiToggle,
        next: true,
      },
      {
        title: 'Tarih aralığı',
        text: 'Analiz edilecek dönem. Tarihler seçilince altta <b>ANALİZİ BAŞLAT</b> düğmesi çıkar.',
        find: () => panelCard(/^Tarih Aralığı$/),
        next: true,
      },
      {
        title: 'Rehber her zaman burada',
        text: 'Bir işi yapmak istediğinde köşedeki kırmızı <b>?</b> simgesine tıklayıp görevi seç. Duraklattığın görevlere de oradan dönersin.',
        find: () => document.getElementById('guide-button'),
        next: true,
      },
    ],
  },

  {
    id: 'risk',
    title: 'Çığ riski analizi yap',
    steps: [
      openStations,
      ...chooseStationAndDates,
      ...exploreTerrain(
        'Şimdi sıra sende. Kartlara tek tek tıkla: kamera o yamaca, karşısından bakacak şekilde gider ve bölge <b>sarı işaretle</b> gösterilir. Araziyi döndürüp yamaçları incele. Eğimi <b>25°–40°</b> olan, sana uygun bölgenin kartı seçili kalsın, sonra <b>Seçtim</b>\'e bas. Bu aralıkta bölge yoksa sol üstten geri dönüp başka bir konum seç (düz arazide çığ olmaz).',
      ),
      ...confirmPoint(/Snowpack Analizi/, 'Snowpack Analizi', '/analytics/snowpack-analysis'),
      {
        title: 'Hava verisini hazırla',
        text: 'İlk karta (<b>SMET Dosyası Oluştur</b>) tıkla. Seçilen yerin ve dönemin hava verisi (sıcaklık, nem, rüzgâr, yağış, güneş) indirilip kar modelinin okuyacağı dosyaya çevrilir. Dosya bilgisayarına da iner.',
        find: () => byText('button', /^1\. SMET DOSYASI/),
        done: () => !!byText('button', /Oluşturuluyor|SMET Hazır/),
      },
      {
        title: 'Hava verisi hazırlanıyor',
        text: 'Hava verisi indirilip dosyaya çevriliyor. Bitince rehber kendiliğinden devam eder.',
        free: true,
        done: () => !!byText('button', /SMET Hazır/),
      },
      {
        title: 'Kar modelini çalıştır',
        text: 'İkinci karta (<b>Snowpack Modelle</b>) tıkla. Model kar örtüsünü katman katman, saat saat hesaplar.',
        find: () => byText('button', /^2\. SNOWPACK MODELLE/),
        done: () => !!findText(/Snowpack Simülasyonu Çalışıyor/) || !!byText('button', /Simülasyon (Çalışıyor|Tamamlandı)/),
      },
      {
        title: 'Model çalışıyor',
        text: 'Penceredeki yüzde ve <b>simüle edilen zaman</b> modelin gerçek ilerlemesini gösterir. Uzun dönemlerde bir dakika kadar sürebilir; bitince rehber kendiliğinden devam eder.',
        free: true,
        done: () => !!byText('button', /Simülasyon Tamamlandı/),
      },
      {
        title: 'Kar profilini aç',
        text: 'Üçüncü karta (<b>NiViz ile Görselleştir</b>) tıkla: sonuç dosyası iner ve NiViz açılır; dosyayı orada <b>File → Open profile</b> ile açabilirsin. Bu adım da bitince sağ altta ileri oku çıkar.',
        find: () => byText('button', /^3\. NİVİZ/),
        done: () => !!byText('button', /NiViz Açıldı/),
      },
      {
        title: 'Risk analizine geç',
        text: 'Sağ alttaki kırmızı <b>ok</b>a tıkla.',
        find: () => first('button[aria-label="Risk analizine geç"]'),
        done: () => onPage('/analytics/risk-calculation'),
      },
      {
        title: 'Risk hesaplanıyor',
        text: 'Kar modeli ve hava verisi birleştirilip her saat için risk hesaplanıyor. Birkaç saniye sürer.',
        free: true,
        done: () => !!reportButton(),
      },
      {
        title: 'Grafikleri incele',
        text: 'Sayfayı aşağı kaydırıp tüm grafiklere bak; bir noktanın üzerine gelince o saatin ayrıntıları çıkar.<br/>• <b>S</b>: kar örtüsünün kararsızlığı<br/>• <b>M</b>: hava koşullarının (kar yağışı, rüzgâr, ısınma) tetikleme etkisi<br/>• <b>R</b>: ikisinden hesaplanan son risk, 0–100; 80 ve üstü kritik<br/>İncelemen bitince <b>Bitirdim</b>\'e bas ya da doğrudan <b>Rapor</b>\'a tıkla.',
        free: true,
        next: true,
        nextLabel: 'Bitirdim',
      },
      {
        title: 'Rapor al',
        text: '<b>Rapor</b>\'a tıkla. Riski 80 ve üstü olan günler listelenir. Hiç yoksa uyarı çıkar; o zaman rapor alınamaz.',
        find: reportButton,
        free: true,
        done: () => !!daySelector(),
        next: true,
      },
      {
        title: 'Günü seç',
        text: 'Rapor almak istediğin güne tıkla. Rapor seçilen günü ve önceki/sonraki günü kapsar. Hazırlanması 1–2 dakika sürer, PDF kendiliğinden iner.',
        find: () => widen(daySelector(), 600),
        free: true,
        next: true,
      },
      {
        title: 'Tamamlandı',
        text: 'Çığ riski analizi bu kadar. Aynı yeri 3D görmek için sonuç kutusundaki <b>Simülasyon</b> düğmesini kullanabilirsin.',
        next: true,
      },
    ],
  },

  {
    id: 'simulation',
    title: '3D çığ simülasyonu',
    steps: [
      {
        title: 'Simülasyonu aç',
        text: 'Risk ekranındaki <b>Simülasyon</b> düğmesi bu sayfayı yeni sekmede açar. Buradan da açabilirsin.',
        find: () => byText('button', /^Simülasyon$/),
        skip: () => onPage('/analytics/simulation'),
        done: () => onPage('/analytics/simulation'),
        open: { label: 'Simülasyonu aç', href: simulationHref },
      },
      {
        title: 'Arazi yükleniyor',
        text: 'Seçilen noktanın çevresindeki arazi üç boyutlu hazırlanıyor.',
        find: () => findText(/Arazi yuk/),
        done: terrainLoaded,
      },
      {
        title: '3D arazi',
        text: 'Sürükleyerek döndür, fare tekerleğiyle yakınlaştır. Sağdaki oklar da kamerayı hareket ettirir. Biraz dene, sonra <b>İleri</b>\'ye bas.',
        free: true,
        next: true,
      },
      {
        title: 'Konum',
        text: 'Başka bir yer için enlem ve boylamı yazıp <b>YÜKLE</b>\'ye bas. Hazır yükseklik verisi Van-Bahçesaray ve Bitlis-Dideban çevresinde var; başka bölge için <b>TIF</b> ile kendi yükseklik dosyanı yükle.',
        find: () => first('input[placeholder="Enlem"]')?.parentElement ?? null,
        next: true,
      },
      {
        title: 'Kar miktarı',
        text: 'Bırakılacak kar kütlesinin büyüklüğünü seç.',
        find: () => simSection(/^Kar Yükü$/),
        next: true,
      },
      {
        title: 'Kar bırak',
        text: 'Araziye sol tıkla: tıkladığın yerden kar yamaç aşağı akar. <b>R</b> tuşu ya da <b>SIFIRLA</b> baştan başlatır. Birkaç kez dene, sonra <b>İleri</b>\'ye bas.',
        free: true,
        next: true,
      },
      {
        title: 'Bariyer',
        text: 'Genişliği, boyu ve açıyı seçip bariyer ekleme modunu aç, sonra araziye tıklayıp yerleştir. Karın bariyerde nasıl durduğunu ya da yön değiştirdiğini görürsün.',
        find: () => simSection(/^Bariyer$/),
        next: true,
      },
      {
        title: 'Görünüm',
        text: '<b>Heatmap</b> karın en çok biriktiği yerleri renkle gösterir.',
        find: () => simSection(/^Görünüm$/),
        next: true,
      },
    ],
  },

  {
    id: 'planner',
    title: 'İstasyon planlayıcı',
    steps: [
      {
        title: 'Planlayıcıyı aç',
        text: 'Yeni bir ölçüm istasyonu kurmayı düşündüğün yerin arazisini inceler.',
        skip: () => onPage('/station-planner'),
        done: () => onPage('/station-planner'),
        open: { label: 'Planlayıcıyı aç', href: () => '/station-planner' },
      },
      {
        title: 'Yer seç',
        text: 'Haritada istasyon kurmayı düşündüğün yere tıkla. Çevresindeki 20 × 20 km\'lik arazi taranır.',
        find: () => first('.leaflet-container'),
        free: true,
        done: () => !!findText(/3D Arazi/),
      },
      {
        title: 'Taranan alan',
        text: 'Renkli kare taranan alan (yükseklik), numaralı noktalar çevredeki en yüksek beş tepe. Karenin içinde başka bir yere tıklayarak yeni nokta seçebilirsin.',
        find: () => first('.leaflet-container'),
        next: true,
      },
      {
        title: '3D görünüm',
        text: 'Aynı alan üç boyutlu. Sürükleyerek döndürebilirsin; araziye tıkladığın noktaların enlem, boylam, yükseklik ve eğimi sol altta listelenir.',
        find: () => findText(/3D Arazi/)?.parentElement ?? null,
        next: true,
      },
      {
        title: 'Görünüm',
        text: '<b>Yan yana</b> haritayla 3D araziyi birlikte, <b>Tam ekran 3D</b> araziyi tam ekran gösterir.',
        find: () => byText('button', /Yan yana/)?.parentElement ?? null,
        next: true,
      },
    ],
  },
]
