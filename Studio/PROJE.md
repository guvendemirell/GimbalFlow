# GimbalFlow 2.1.0

Windows 11 x64, Linux x86-64 ve macOS 13+ için derleme ve test bilgileri. Windows paketini hazırlamak için aynı sürümün tam proje arşivindeki veya kurulumundaki bin ve runtime klasörlerini Studio altına kopyalayın.

## 2.1 sürümü

GimbalFlow markası, uygulama simgeleri ve altı arayüz teması eklendi. themes.py kullanıcı tercihini QSettings ile saklar. Arayüz renkleri theme.css üzerinden gelir. GimbalFlow.exe, GimbalFlow.app ve gimbalflow başlatıcıları aynı çalışma dosyalarını kullanır. Windows yedeği C:\Users\Administrator\Documents\Codex altında yeni sürüm klasörüne yazılır.

## 2.0 sürümü

- Donanım algılama ve kodlama sırası hardware.py içindedir. FFmpeg ile kısa deneme yapılır. Intel Quick Sync, VA-API ve VideoToolbox seçenekleri eklendi. Her GPU işlevi ayrı kontrol edilir. GPU yoksa x264 ve CPU işlemleri çalışır.
- accelerator.py NVIDIA CUDA ve NVOF, compute.py OpenCL ve Apple Metal, gpu/compute.cl ortak FP32 çekirdekleri, gpu/metal.c Metal bağlantısıdır. Gerçek donanım üzerinde sayısal karşılaştırma geçmeden GPU kullanılmaz. Core ML ve Neural Engine entegrasyonu yoktur.
- Programın kaynak yedeği yalnızca Windows kurulumunda oluşturulur. Tüm platformların ortak kodu ve paketleme betikleri Kaynak ZIP içindedir. Hazır Windows bağımlılıkları için kurulu kopyanın bin ve runtime dizinlerini kullanın.
- Önceki sürümün işlemci testleri yol göstericidir. İmzalanmamış Windows ve Mac paketlerini gerçek bilgisayarda, GPU işlemlerini sürücü yüklü kartta ayrıca doğrulayın.

## Dosyalar

- `studio.py` arayüz, `support.py` kuyruk, tanı ve çıktı kontrolü, `media_tools.py` paket içi araçlar.
- `effects.py` OpenColorIO ve OpenCV ile işlemcide 8 bit SDR renk dönüşümü ve efektler uygular. İki katmanın zaman aralığı ortaktır. Renk tüm bölüme uygulanır. `test_effects.py` LUT, efektler, zaman, ses ve sabitlemeyi doğrular.
- `engine.py` iki geçişli hareket kestirimi ve görüntü dönüşümü, `motion.py` profiller ve sensör işlemleri.
- `pathopt.py` ve `vidstab/` hareketli sahneler için L1 kamera yolu. Kaynak ve yeniden derleme yönergeleri `vidstab/BUILD.txt` içinde.
- `accelerator.py`, `gpu/`, `trt_optional.py` NVIDIA işlemleri. TensorRT isteğe bağlıdır. Standart ayarda CUDA ve FP16 açık, TensorRT kapalıdır.
- `quality.py`, `benchmark.py` ve `test_path.py` ölçüm ve testler. `train.py` ve `train_detail.py` eğitim betikleridir.

## Çalıştırma ve doğrulama

Windows'ta tam kopyanın Studio dizinindeki GimbalFlow.exe'yi çalıştırın. Kartımı test et raporunda paket içi FFmpeg ve ffprobe, vid.stab L1, CUDA, NVENC ve NVDEC sonuçlarını kontrol edin. Ardından Örnekler ile Yuruyus.mp4 ve Ornek.mp4 dosyalarını ayrı ayrı dışa aktarın. Gerçek yürüyüş videosunda kadrajı, jöleyi ve ses eşleşmesini de kontrol edin.

Linux'ta Python 3.12, NumPy, opencv-python-headless, PySide6 Essentials, sistem FFmpeg ve ffprobe ile kaynak ZIP'i test edilebilir. Studio dizininde aşağıdaki komutları çalıştırın.

```sh
python -m pip install opencolorio==2.6.0
(cd vidstab && gcc -O3 -shared -fPIC -DVIDSTAB_STATIC_DEFINE -DUSE_IPM lpsolver_ipm.c denge_path.c -lm -o denge_path.so)
python test_path.py
python test_effects.py
python test_hardware.py
python benchmark.py
```

Önceki işlemci testlerinde 120 karelik yapay yürüyüş örneğinde %6 kırpma ile yaklaşık 2,49 → 0,10 px/kare² ölçüldü. Bu sonuç gerçek çekimler için garanti vermez. Yeni kurulumun ve RTX 2060 Mobil işlemlerinin fiziksel Windows 11'de doğrulanması gerekiyor.

## Yedekleme ve paketleme

Studio dizininde Python 3.12 veya yerleşik Windows yorumlayıcısı `runtime\python.exe` kullanılabilir. Çıktı üst dizine yazılır. Aynı isimdeki önceki arşivi saklamak için önce farklı bir ad verin. ZIP'ler otomatik güncellenmez.

- `python package.py --source-only` küçük kaynak ZIP'ini yeniler.
- `python package.py --full-zip` tüm projeyi runtime ve bin ile arşivler.
- `python package.py` NSIS 3 ve makensis ile kurulum üretir. Üst dizinde temiz bir çalışma alanı kullanın. Önceki build dizini varsa taşıyın. Hazır GimbalFlow.exe ve modüller kaynakla birlikte gelir. C veya CUDA dosyalarını değiştirirseniz README.txt ve vidstab/BUILD.txt içindeki derleme adımlarını uygulayın.
- Yeni modül dizinleri veya yeni veri dosyaları eklendiğinde package.py içindeki dosya seçim listesini gözden geçirin. Kaynak yedeği kişisel video ve raporları taşımak için tasarlanmamıştır.

## Linux ve macOS paketlerini üretme

Linux x86-64 üzerinde Python 3.12, Pillow, GCC, curl ve Zig 0.13.0 kullanın. Paketleme betiği kaynakları dependencies.json içindeki SHA-256 değerleri ile denetler. Değişebilen indirme adresleri için ilk derlemenin deps dizinindeki dosyaları saklayın. Önce temiz üst dizinde çalışın.

- Linux için squashfs-tools, dpkg-deb ve zstd gerekir. Studio dizininde python package_unix.py linux çalıştırın.
- Mac için mkfs.hfsplus (hfsprogs), planetbeing/libdmg-hfsplus projesinin hfsplus ve dmg araçları gerekir. OpenSSL 3 ile bu araçları derlerken FileVault desteği olmadan derleyin. python package_unix.py arm64 ve python package_unix.py x64 iki bağımsız DMG oluşturur. Geliştirici imzası ve Apple noter onayı ayrıca yapılmalıdır.
- --stage seçeneği paketleme öncesi dizini oluşturur. Kurulu Linux sürümünde gimbalflow --self-test komutu uçtan uca örnek video testi yapar. Mac üzerinde uygulamanın Contents/MacOS/GimbalFlow dosyasını --self-test ile çalıştırabilirsiniz.
- Windows için package.py kullanın. Tam-Proje ZIP Windows bağımlılıklarını ve tüm sistemlerin ortak kaynak kodunu taşır. Linux ve macOS bağımlılıkları o sistemlerin ayrı dağıtımlarında bulunur.
