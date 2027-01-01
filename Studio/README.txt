GimbalFlow 2.1.0  |  Windows • macOS • Linux

TEMA
• Üst çubuktan Kehribar, Okyanus, Orkide, Nane, Gül veya açık renkli
  Porselen temasını seçin. Seçim kullanıcı hesabınızda otomatik saklanır.
  Tema yalnızca arayüzü değiştirir. Video renkleri Efektler sekmesinden ayarlanır.
• Video seçmek için GimbalFlow logosuna tıklayın veya videoyu üzerine bırakın.

DONANIM SEÇİMİ
• Donanım sekmesi algılanan kartları ve örnek klipte çalışan kodlayıcıyı
  gösterir. Otomatik ayar her klipte gerçek bir H.264 denemesi yapar.
  Sonuç raporu o dosyada kullanılan kodlayıcıyı ve GPU işlemlerini gösterir.
• Hareket modeli ve görüntü düzeltme ayrıca sayısal olarak sınanır.
  Windows ve Linux'ta CUDA, ardından OpenCL GPU denenir. macOS'ta Metal
  kullanılır. Başarısız adımlar işlemcide çalışır. Efekt ve renkler CPU'dadır.
• H.264 seçenekleri Windows'ta NVIDIA NVENC, AMD AMF ve Intel Quick Sync,
  Linux'ta bunlara ek olarak VA-API, macOS'ta VideoToolbox'tır.
  Kullanılabilirlik GPU, sürücü, dosya ve çözünürlüğe bağlıdır.
  GPU işlemlerini devre dışı bırakmak için kodlayıcıyı İşlemci seçin,
  GPU ile AI ve düzeltme ile donanımlı video çözme kutularını kapatın.
• Kartımı test et düğmesi GPU ve işlemci sonuçlarını yerel rapora kaydeder.
  Yapay örneklerin sonuçları gerçek çekimlerdeki başarıyı garanti etmez.
  Uygulama bir internet hizmeti veya harici Python kurulumu gerektirmez.

macOS 13 VE ÜZERİ
• Apple Silicon veya Intel işlemcinize uygun DMG dosyasını açın.
  GimbalFlow uygulamasını Applications klasörüne sürükleyin.
  Görüntüyü çıkarın. Uygulamayı Applications içinden başlatın.
  Paket Apple tarafından noter onaylı değildir. Gatekeeper açılışı
  engelleyebilir. Kaynağa güvenmiyorsanız açmayın.
  Metal ve VideoToolbox Apple sistem bileşenleridir. NVIDIA sürücüsü gerekmez.

LINUX x86-64
• Güncel 64 bit masaüstü dağıtımı gerekir. Debian 12 veya daha yeni sürümler
  önerilir. AppImage için dosyada çalıştırma izni verin veya terminalde
  chmod +x GimbalFlow-2.1.0-Linux-x86_64.AppImage
  ./GimbalFlow-2.1.0-Linux-x86_64.AppImage
  FUSE yoksa aynı komutun sonuna --appimage-extract-and-run ekleyin.
• Alternatif olarak Debian veya Ubuntu için indirme klasöründe
  sudo apt install ./GimbalFlow-2.1.0-Linux-amd64.deb
  Ardından uygulama menüsünden veya gimbalflow komutuyla açın.
  Paketle gelen tanı için gimbalflow --self-test kullanabilirsiniz.
  VA-API için /dev/dri/renderD* erişimi, OpenCL ve CUDA için uygun sürücü
  gerekir. Uygulamayı normal kullanıcı hesabıyla çalıştırın.
• Windows dışındaki paketlerde kaynak yedeği otomatik oluşturulmaz.
  Arşivlemek için ayrı Kaynak ZIP dosyasını saklayın.

WINDOWS 11 x64
• Kurulum yönetici izniyle C:\Program Files\GimbalFlow klasörüne yapılır.
  Programı Başlat menüsünden veya masaüstü kısayolundan açın. Bu sürüm
  dijital olarak imzalanmamıştır. Python kurulumu gerekmez.
• Proje ve kaynak arşivi C:\Users\Administrator\Documents\Codex altında
  GimbalFlow 2.1.0 klasörüne yedeklenir. Aynı ad varsa yeni bir numara
  eklenir. Kaldırma bu yedeği silmez. Başka hesapta devam etmek için yedek
  klasöründeki Kaynak.zip ile biten dosyayı kullanın. Bu, kurulum anının
  kopyasıdır. Güncel geliştirme adımları yedekteki Studio\PROJE.md içindedir.
• FFmpeg 9.1 ve ffprobe 9.1 Windows x64 sürümleri bin klasörüne dahildir.
  GimbalFlow, video işlemleri için yalnızca bu kopyaları kullanır. Ayrı kurulum,
  WinGet veya internet gerekmez. Bilgisayardaki FFmpeg ve PATH değişmez.
  GimbalFlow.exe'yi taşırken tüm klasörü birlikte taşıyın. Eksik dosya hatasında
  programı yeniden kurun. Kartımı test et raporunda her
  iki aracın sürümünü ve “Paket içi” ifadesini kontrol edebilirsiniz.
  Windows 11 N sürümünde Media Feature Pack gerekebilir.
• Dizüstünü prize takın, güncel NVIDIA sürücüsü kullanın. Kartımı test et
  düğmesine basın. Sonuç penceresinden Kopyala ile raporu alabilirsiniz.
  Rapor yerel uygulama verisindeki GimbalFlow / Raporlar dizinine
  kaydedilir. Tam konum pencerede yazılıdır. Hiçbir video yüklenmez.
• Örnekler → 4 sn önizle → yan yana karşılaştır. Sonra Video ekle
  veya dosyalarınızı pencereye bırakın. İlk deneme için Otomatik, güç %100,
  kırpma %6, AI ve jöle açık, diğer görüntü iyileştirmeleri kapalı önerilir.
  Daha yoğun hareket için Yürüyüş, Koşu veya Sanal gimbal deneyin.

1.3.0 • EFEKTLER VE RENK
• Efektler sekmesinde 20 efekt ve 16 renk stili var. Bunlar başlangıçta
  kapalıdır. Örneğin Efekt 1 için Işık sızıntısı, Efekt 2 için Altın toz,
  Renk için Sinematik seçin. Her efektin şiddetini ayrı ayarlayabilirsiniz.
• Hız, Başla ve Süre iki efekt için ortaktır. Başla, seçtiğiniz video
  bölümünün başından sayılır. Süre sıfırsa efekt bölümün sonuna kadar sürer.
  Renk ayarları seçili bölümün tamamını etkiler. Kendi renk tablonuzu
  LUT yükle düğmesiyle seçebilirsiniz (.cube, en fazla 64 MB).
• Sabit kare örneği görünümü tahmin etmenizi sağlar. Hareketi ve zamanlamayı
  kontrol etmek için 4 sn önizle düğmesine basın. Zaman ayarına göre önizleme
  efektin başladığı noktadan açılabilir. Sonucu MP4 dışa aktar ile kaydedin.
• Sabitlemeden yalnızca efekt uygula seçeneği kamera düzeltmesini atlar.
  Sabitleme de istiyorsanız kutuyu boş bırakın. Efekt ve renk hesaplamaları
  işlemcide OpenCV ve OpenColorIO 2.6 ile çalışır. NVIDIA hızlandırması
  desteklenen sabitleme ve kodlama adımlarında kullanılabilir.
• Renk işlemleri 8 bit SDR içindir. Bazı hareketli efektler hızlı ışık ve
  parlaklık değişimleri içerir. Işığa duyarlıysanız bunları kullanmayın.

1.2.1 İLE GELEN YENİLİKLER
• Windows için FFmpeg ve ffprobe ayrı işlemler olarak paket içinden çalışır.
  FFmpeg lisansı ve kaynak bilgileri licenses/FFmpeg klasöründedir.
  Bu güncelleme sabitleme algoritmasını değiştirmez.

1.2 İLE GELEN YENİLİKLER
• Örnekler düğmesi iki yapay klip ekler. Yuruyus.mp4 seçili gelir.
  Bu klip yatay kaydırmaya eklenen adım hareketi, dönme ve jöle etkisi
  içerir. Eski sabit kadraj örneği için kuyruktan Ornek.mp4 seçin.
• İlk testte Otomatik, %100 güç, en fazla %6 kırpma, vid.stab L1, yapay
  zekâ ve jöle düzeltme açık kalsın. Kaynak boyutuyla başlayın. 4 saniyelik
  önizlemeyi izleyin ve MP4 dışa aktar düğmesiyle kaydedin. L1 ile eski
  yöntemi kıyaslamak için aynı kaynakta sadece L1 seçeneğini değiştirin.
• Hareketli sahnelerde kamera yolunu hesaplarken kırpma sınırına göre
  görüntünün ne kadar dönebileceği ve kayabileceği belirlenir. GimbalFlow,
  vid.stab çözücüsüyle hız, ivme ve ivmedeki ani değişimleri birlikte
  azaltmaya çalışır. Uzun sahneler örtüşen bölümlerde işlenir. Üst üste
  filtreleme yapılmaz. Nihai dönüşüm tek seferde uygulanır.
• L1 hesabı işlemcidedir. NVIDIA kartında uygun sürücüyle optik akış,
  hareket modeli, görüntü dönüşümü, çözme ve kodlama kullanılabilir.
  TensorRT kutusunu özel olarak kurmadıysanız boş bırakın.
• Sabit kadraj, Tripod, çok kısa sahne ve sabit hızlı düzgün kaydırmalarda
  ayrı hesap kullanılır. L1 çalışmazsa standart yumuşatma devreye girer.
  Tek dosya sonuçlarında L1 uygulanan kare sayısı veya geri dönüş nedeni
  görülür. Kartımı test et, L1 için ayrı bir sayısal test de yapar.
• Tam Yuruyus.mp4 klibi tek başına kaydedilirse çıktı tekrar açılır.
  Sarsıntı değeri, ardışık karelerde görüntü merkezi hareketinin farklarının
  kareli ortalama kareköküdür. Birim px/kare², ölçek 640 × 360, hız 30 FPS.
  Düşük değer daha akıcı harekete işaret eder. Toplam yatay kayma da
  raporlanır. Bu örnekte amaç, kamera kaydırmasını korumaktır.
• Yakından geçen nesneler, çok az doku, hareket bulanıklığı ve ani yön
  değişiklikleri tahmini yanıltabilir. Hızlı çekimlerde kırpmayı artırmak
  sabitleme için alan sağlar ancak görüş alanını daraltır.

1.1 İLE GELEN DÜZELTMELER
• Sabit kadrajda kamera yolunun merkezi ve görüntü boyunca değişen
  kaymalar ayrıca hesaplanır. Referans kareye güvenilir eşleşme bulunamazsa
  ardışık kareler kullanılır. Bu düzeltme Otomatik, Yürüyüş ve Tripod
  modlarında jöle seçeneği açıkken kullanılabilir.
• Tek dosya kaydından sonra ilk dört saniye kaydedilen MP4 ile karşılaştırılır.
  Sonuç penceresinden asıl MP4'ü açabilirsiniz. Analiz et tek başına kayıt yapmaz.
• Kart testi ve tam Ornek.mp4 kaydı 120 kare üzerinden dikey ve yatay
  hareketi, ayrıca ortadaki çizginin eğriliğini ölçer. Yol kenarının ve
  çizgi merkezinin konumlarının standart sapması ile her karede çizginin
  doğruya uzaklığının kareli ortalama karekökü raporlanır. Birim, 640 × 360
  ölçeğinde pikseldir. Küçük değer daha iyidir. Bu ölçümler yalnızca
  paketteki test desenine özgüdür. Gerçek çekimlerin sonucu farklı olabilir.

KULLANIM
• Önizleme seçilen başlangıçtan en fazla 4 saniyeyi güncel ayarlarla işler.
  Karşılaştırma oynatıcısı sessiz, 20 FPS ve küçültülmüş görüntü kullanır.
  Sonucu tam kalitede görmek için MP4 dışa aktar düğmesine basın. Ayar
  değiştirince önizlemeyi yenileyin. Kısa örnek ile tüm klibin kırpması ve
  hareket yolu farklı olabilir.
• Başla ve Bitir saniye cinsindendir. Bitir sıfırsa klibin sonuna gidilir.
  Yalnızca bu bölüm dışa aktarılır. Önizleme öncesinde zaman çizelgesi
  başlangıç noktasını seçer. Önizleme sonrasında karşılaştırmayı tarar.
• Analiz et, seçilen bölümün hareket grafiğini ve önerilen profili üretir.
  Turuncu sütunlar o klibe göre yüksek hareketi gösterir. Kesme noktaları ve
  görüntüdeki nesneler ölçümü etkiler. Grafik üzerine gelerek detayları görün.
• %6 kırpma, yatay ve dikey toplam daralmayı ayrı ayrı %6 ile sınırlar.
  Bu sınırda düzeltmenin gücü azaltılır. Tripod sabit kadrajı, Sanal gimbal
  yumuşak kaydırmayı hedefler. Kamera dönüşünde güçlü ayarlar doğal hareketi
  azaltabilir. Kenar tamamlamada önceki kare ve yansıtılmış sınır kullanılır.
  Hızlı harekette tekrarlanan kenar görürseniz kapatın.
• Nesne seç düğmesine basıp ilk karede dokulu bir bölgeye tıklayın. Bu,
  seçilen noktanın çevresini takip eder. Hedef kaybolduğunda veya kesmede
  takip durabilir. Ufuk çizgisi algılama uzun yatay çizgilere dayanır.
  Jöle düzeltme satır veya sütunlardaki hareket farklarını tahmin eder.
  Bunlar deneysel işlevlerdir. Hatalı sonuçta ilgili seçeneği kapatın.
• Jiroskop desteği, uygun GoPro gpmd/GYRO kaydı veya eşzamanlı CSV/GCSV
  dosyasıyla çalışır. CSV başlığı t,gx,gy,gz olmalı, zaman saniye ve açısal
  hız radyan/sn olmalıdır. GCSV tscale ve gscale okunur. Yalnızca optik
  eksen dönüşü ve görüntü ile yeterli korelasyon varsa kullanılır. Otomatik
  saat eşleştirme, lens kalibrasyonu ve her telefonun özel verisi desteklenmez.
• Görüntü sekmesi. Çözünürlük yükseltme en-boy oranını korur, kısa kenarı
  1080 veya 2160 piksel hedefler. Çok geniş videolarda boyut sınırlanır.
  Büyütmede AI ayrıntı desteği, uzun kenarı en fazla 2200 piksel olan daha
  küçük kaynaklarda eğitimli 2× parlaklık modeliyle çalışır. Son ölçekleme
  Lanczos'tur. Hafif bulanıklık azaltma yaklaşık ters filtre, ışık titremesi
  giderme zamansal parlaklık filtresi ve 60 FPS seçeneği FFmpeg hareket
  enterpolasyonu kullanır. Bunlar kayıp ayrıntıyı garanti etmez. 60 FPS
  yalnızca daha düşük kare hızlarında çalışır ve özellikle 4K'da yavaştır.
• Kuyrukta birden fazla klip varsa Tüm kuyruğu işle seçeneği aynı ayarlarla
  sırayla işler. Harici jiroskop ve elle seçilen hedef tek video içindir.
  Kayıt klasöründe ilk dosya korunur. Aynı isim varsa numara eklenir.
  Duraklatma ve iptal kare sınırında uygulanır. Son kodlama adımı bekletebilir.
  İlerleme ve tahmini kalan süre geçerli işlem aşaması içindir.
• İlk video ve varsa ilk ses akışı kullanılır. Çıkış H.264 / AAC, 8 bit SDR.
  Değişken kare hızı ortalama sabit hıza çevrilir. HDR, özel renk profilleri,
  altyazılar, ek ses kayıtları ve üst veriler korunmayabilir.

RTX 2060 MOBILE
• Windows NVIDIA sürücüsündeki nvcuda.dll kullanılır. CUDA Toolkit kurmak
  gerekmez. RTX 2060 için sm_75 kodu ve yeni kartlar için PTX dosyası vardır.
  Sürücü ve sayısal kontroller uygunsa yapay zekâ hareket modeli ve bikübik
  görüntü düzeltmesi CUDA'da çalışır. FP16, ara aktivasyonların yarım
  hassasiyete yuvarlanmasıdır. Ayrı NVENC kodlama ve NVDEC çözme kontrolleri
  yapılır. NVIDIA Optical Flow API 2.0, 4×4 ızgarayı sınar. OpenCV hareket
  tahminlerini işlemcide iki yönde denetler ve gerekirse yeniden hesaplar. AMD AMF yalnızca kodlama içindir.
• TensorRT 10 isteğe bağlı harici arka uçtur. Bu paket TensorRT içermez.
  Python 3.12 x64 için uyumlu tensorrt modülü ve ilgili bağımlılıkları gömülü
  runtime ortamında erişilebilir olmalıdır. Yoksa doğrudan CUDA kullanılır.
  Program TensorRT kurulumu olmadan çalışır. Bir NVIDIA işlevi desteklenmezse
  diğerleri bağımsız çalışabilir. Sıcaklık ve VRAM için nvidia-smi gereklidir.
• Özellik seçimi, yol planlama, kenar birleştirme, ayrıntı büyütme, görsel
  filtreler ve kare enterpolasyonu işlemciyi de kullanır. Desteğin etkin
  olması hız kazanımını garanti etmez. Çok kısa sahnelerde AI modeli atlanır.
• Grafik arayüzü ve motor Linux üzerinde, sentetik kliplerle denendi. Fiziksel
  Windows, Mac, GPU ve TensorRT testleri bu ortamda yapılamadı.
  Örnek klip ve eğitim verileri yapaydır. Sonuçlar gerçek çekime göre değişir.

AÇIK KAYNAK BİLDİRİMİ
vid.stab, Georg Martius ve katkıda bulunanlar, LGPL-2.1-or-later
https://github.com/georgmartius/vid.stab
Bu dağıtım vid.stab projesinin doğrusal programlama çözücüsünü içerir.
GimbalFlow için uyarlanan kamera yolu modeli ve çözücü ayrı, değiştirilebilir
bir dinamik kitaplık olarak dağıtılır. Tam kaynak, lisans ve derleme adımları vidstab
dizinindedir. Haricî FFmpeg'de vidstab filtresi bulunması gerekmez.

GELİŞTİRİCİ NOTLARI
Kaynak kodu ve model ağırlıkları yedektedir. Temel çalışma bağımlılıkları
CPython 3.12, NumPy 2.2.6, OpenCV 4.11.0.86, PySide6 Essentials 6.8.3.
Lisanslar licenses, runtime veya python dizinlerindedir. Eğitim için ayrı Python
ortamında scikit-learn, train.py ve train_detail.py kullanılır. benchmark.py
Linux'ta video destekli OpenCV ve FFmpeg gerektirir. Test verisi geçicidir.
Derleme örneği (Linux, Zig 0.13, binutils, NSIS 3)
python icon.py
zig cc -target x86_64-windows-gnu -Os -luser32 launch.c app.res -o GimbalFlow.exe
objcopy --subsystem windows GimbalFlow.exe
zig cc -target x86_64-windows-gnu -Os -shared -Igpu gpu/flow.c -o gpu/flow.dll
gpu/build.py betiğini gpu dizininde NVRTC ve ptxas 12.1 ile çalıştırın.
Ardından program dizininde python package.py çalıştırın. Üst dizinde yeni
build klasörü oluşturulur. Önceden var olan klasörün üzerine yazılmaz.
