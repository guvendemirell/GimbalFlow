<p align="center"><img src="Studio/wordmark.png" width="210" alt="GimbalFlow"></p>

# GimbalFlow 2.1.0

Windows, macOS ve Linux için Türkçe arayüzlü video sabitleme ve efekt uygulaması. Videolar yerel olarak işlenir.

**[Tanıtım videosunu indir (MP4, 22 saniye)](https://github.com/guvendemirell/GimbalFlow/releases/download/v2.1.0/GimbalFlow-Tanitim.mp4)** · **[Kullanım kılavuzunu indir (PDF, 10 sayfa)](https://github.com/guvendemirell/GimbalFlow/releases/download/v2.1.0/GimbalFlow-Kilavuz.pdf)**

[![Vapur animasyonunda sabitleme öncesi ve sonrası yan yana. Tam tanıtım videosunu indirmek için tıklayın.](docs/GimbalFlow-onizleme.gif)](https://github.com/guvendemirell/GimbalFlow/releases/download/v2.1.0/GimbalFlow-Tanitim.mp4)

## Özellikler

- Turuncu ve altın sarısı Kehribar temasıyla birlikte altı kalıcı arayüz teması
- Yürüyüş sarsıntısı ve jöle etkisi düzeltme, ayarlanabilir kırpma ve yan yana önizleme
- 20 efekt, 16 renk stili, iki efekt katmanı ve özel `.cube` renk tabloları
- Donanım algılama, kısa H.264 kodlama denemesi ve işlemciye otomatik dönüş

| Sistem | Paket | GPU hesaplama seçenekleri |
| --- | --- | --- |
| Windows 11 x64 | EXE | CUDA, OpenCL |
| macOS 13+ Apple Silicon veya Intel | Mimariye göre DMG | Metal |
| Linux x86-64 | AppImage, DEB | CUDA, OpenCL |

## Temalar

Üst çubuktaki **Tema** menüsünden Kehribar, Okyanus, Orkide, Nane, Gül veya Porselen seçin. GimbalFlow seçiminizi hatırlar. Dışa aktarılan videonun renkleri değişmez.

![Altı GimbalFlow teması](Temalar.jpg)

## İlk kullanım

Örnekler düğmesinden bir video seçin. **4 sn önizle** ile karşılaştırmayı açın. **Kartımı test et** düğmesi, kullanılabilen hızlandırma işlemlerini ve kodlayıcıyı raporlar.

Linux paketleri örnek video ile denendi. Fiziksel Windows, Mac ve GPU testleri bekliyor. Kurulum paketleri imzasızdır.

## Geliştirme

Kaynak kodu, modeller, örnek videolar, yerel modüller ve paketleme betikleri [Studio](Studio/) dizinindedir. Kurulum paketleri ve büyük çalışma zamanı bağımlılıkları Git geçmişine dahil edilmez.

- [Ayrıntılı kullanım notları (TXT)](Studio/README.txt)
- [Derleme ve test adımları](Studio/PROJE.md)
- [Üçüncü taraf bileşenler ve lisanslar](Studio/licenses/Bilesenler.txt)

GimbalFlow'nun kendi kodu için ayrıca bir açık kaynak lisansı belirtilmemiştir. Üçüncü taraf bileşenler kendi lisanslarına tabidir.
