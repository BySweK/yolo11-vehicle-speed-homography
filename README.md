# Araç Hız Tahmin ve İhlal Kayıt Sistemi (YOLO11 + BoT-SORT + Homografi)

Bu proje, trafik videolarındaki araçları **YOLO11** ve **BoT-SORT** ile tespit edip takip eden; perspektif dönüşümü (**Homografi**) kullanarak piksel koordinatlarını yaklaşık metre koordinatlarına çeviren ve belirlenen iki sanal çizgi arasındaki geçişlerden hız (`km/s`) ile hız sınırı ihlallerini hesaplayıp `CSV` dosyasına kaydeden bir Python uygulamasıdır.

## Ekran Görüntüsü

> Kendi videonuzdan aldığınız ekran görüntüsünü repo içine `assets/demo.png` olarak yükleyerek aşağıdaki görselin görünmesini sağlayabilirsiniz.

![Uygulama Demo Görseli](assets/ss.png)

## Proje Yapısı

```text
vehicle-speed-estimation-yolo11/
├── assets/
│   └── demo.png            # Uygulama ekran görüntüsü (opsiyonel)
├── outputs/
│   └── hiz_kayitlari.csv   # Çalışma sonrası oluşan CSV hız kayıtları
├── main.py                 # Ana tespit, takip, homografi ve hız hesaplama scripti
├── nokta_sec.py            # Videonun ilk karesinden 4 referans nokta seçme aracı
├── requirements.txt        # Gerekli Python kütüphaneleri
├── .gitignore              # Git tarafından yoksayılacak dosya ve klasörler
└── README.md               # Proje dokümantasyonu
```

## Nasıl Çalışır?

1. **Tespit ve Takip:** `ultralytics` (`YOLO.track` + `botsort.yaml`) ile araç sınıfları (`car`, `motorcycle`, `bus`, `truck`) tespit edilir ve her araca benzersiz bir `track_id` atanır.
2. **Homografi Dönüşümü:** Görüntüde seçilen 4 referans piksel noktası (`src_pts`) ve gerçek dünyadaki yaklaşık genişlik/uzunluk (`width_m`, `length_m`) değerleriyle `cv2.getPerspectiveTransform` matrisi oluşturulur. Her aracın yere temas eden alt orta noktası `(cx, by2)` metre düzlemine `(wx, wy)` olarak izdüşürülür.
3. **Çizgi Geçişi ve Hız Hesabı:** Üst ve alt çizgi geçişleri aşağı/yukarı yönde eşleştirilir. İki geçiş noktası arasındaki metre mesafesi, geçen süreye (`delta_kare / fps`) bölünür ve `3.6` ile çarpılarak `km/s` cinsinden hız bulunur.
4. **CSV Kaydı:** Hızı ölçülen her araç için tek seferlik kayıt oluşturulur.

## Kurulum

```bash
git clone [https://github.com/BySweK/vehicle-speed-estimation-yolo11.git](https://github.com/BySweK/vehicle-speed-estimation-yolo11.git)
cd vehicle-speed-estimation-yolo11
pip install -r requirements.txt
```

## Kullanım

1. Referans noktaları almak için `nokta_sec.py` dosyasını çalıştırıp videonun ilk karesinde sırasıyla **Sol Üst → Sağ Üst → Sağ Alt → Sol Alt** olacak şekilde 4 noktaya tıklayın:

```bash
python nokta_sec.py
```

2. Çıkan koordinatları `main.py` içindeki `CONFIG["src_pts"]` alanına girin; video yolunu (`video_path`), hız sınırını (`speed_limit_kmh`), referans metre değerlerini (`width_m`, `length_m`) ve çizgi oranlarını (`line1_ratio`, `line2_ratio`) kendi kameranıza göre ayarlayın.
3. Ana uygulamayı çalıştırın:

```bash
python main.py
```

Çıkmak için görüntü penceresinde `q` tuşuna basabilirsiniz. Çıktılar varsayılan olarak `outputs/hiz_kayitlari.csv` dosyasına yazılır.

## Örnek CSV Çıktısı (`outputs/hiz_kayitlari.csv`)

| kare_no | track_id | sinif | yon | mesafe_m | sure_sn | hiz_kmh | ihlal |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 142 | 1 | car | asagi | 10.14 | 0.433 | 84.31 | 0 |
| 289 | 4 | car | asagi | 10.28 | 0.367 | 100.84 | 1 |
| 415 | 7 | truck | yukari | 9.92 | 0.533 | 67.00 | 0 |
| 530 | 11 | car | asagi | 10.05 | 0.400 | 90.45 | 1 |

* `ihlal`: Hız sınırı (`speed_limit_kmh`) aşıldığında `1`, sınır içindeyse `0` olarak kaydedilir.

## Bilinen Kısıtlar

* Referans genişlik ve uzunluk değerleri yaklaşık girildiğinde mutlak hız değerlerinde sapma oluşabilir; daha yüksek doğruluk için gerçek yol ölçümleri kullanılmalıdır.
* Yol yüzeyinin düz olduğu varsayılır; eğimli yollarda ve değişken FPS değerlerinde ölçüm hassasiyeti düşebilir.
* Homografi dönüşümü alt orta nokta `(cx, by2)` üzerinden yapılır; büyük araçlarda (kamyon, otobüs) kutu sınırının zemine temas noktası perspektif nedeniyle hafif kayabilir.
