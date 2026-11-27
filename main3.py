import csv
from pathlib import Path
import cv2
import numpy as np
from ultralytics import YOLO


# Hazır Ayarlar

CONFIG = {
    "video_path": "DenemeVideo/video1.mp4",
    "model_path": "yolo11n.pt",
    "speed_limit_kmh": 90.0,
    "width_m": 3.5,
    "length_m": 10.0,
    "src_pts": [
        [310.0, 208.0],  # Sol üst
        [410.0, 209.0],  # Sağ üst
        [413.0, 279.0],  # Sağ alt
        [290.0, 283.0],  # Sol alt
    ],
    "line1_ratio": 0.45,
    "line2_ratio": 0.70,
    "vehicle_classes": [2, 3, 5, 7],
    "csv_path": "outputs/hiz_kayitlari.csv",
}

KIRMIZI = (0, 0, 255)
YESIL = (0, 255, 0)
MAVI = (255, 0, 0)
BEYAZ = (255, 255, 255)

# src_pts : Örnek videodan şeritler 4 köşe noktası seçilerek elde edilmiştir.
# Şeritler arası genişlik ve yükseklik gerçek hayata yaklaşık değerler üzerinden oluşturulmuştur.

def homografi_matrisi_olustur(src_pts, width_m, length_m):
    src = np.float32(src_pts)
    dst = np.float32([
        [0.0, 0.0],
        [width_m, 0.0],
        [width_m, length_m],
        [0.0, length_m],
    ])
    return cv2.getPerspectiveTransform(src, dst)


def piksel_to_metre(px, py, matrix):
    nokta = np.float32([[[px, py]]])
    donusmus = cv2.perspectiveTransform(nokta, matrix)[0][0]
    return float(donusmus[0]), float(donusmus[1])


def main():
    matrix = homografi_matrisi_olustur(
        CONFIG["src_pts"],
        CONFIG["width_m"],
        CONFIG["length_m"],
    )

    model = YOLO(CONFIG["model_path"])
    cap = cv2.VideoCapture(CONFIG["video_path"])
    if not cap.isOpened():
        raise SystemExit("Video Açılamadı.")

    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    fps = fps if fps and fps > 0 else 30.0

    cizgi1_y = int(h * CONFIG["line1_ratio"])
    cizgi2_y = int(h * CONFIG["line2_ratio"])
    hiz_limiti = CONFIG["speed_limit_kmh"]

    csv_yolu = Path(CONFIG["csv_path"])
    csv_yolu.parent.mkdir(parents=True, exist_ok=True)

    onceki_cy = {}
    giris_bilgi = {}
    hizlar = {}
    kare_no = 0

    with open(csv_yolu, mode="w", newline="", encoding="utf-8") as csv_dosya:
        yazici = csv.writer(csv_dosya)
        yazici.writerow([
            "kare_no", "track_id", "sinif", "yon",
            "mesafe_m", "sure_sn", "hiz_kmh", "ihlal"
        ])

        while True:
            ok, frame = cap.read()
            if not ok:
                break

            kare_no += 1

            results = model.track(
                frame,
                classes=CONFIG["vehicle_classes"],
                persist=True,
                tracker="botsort.yaml",
                verbose=False,
            )
            boxes = results[0].boxes

            if boxes is not None and boxes.id is not None:
                cls_list = boxes.cls.tolist() if boxes.cls is not None else [None] * len(boxes.id)

                for box, tid, cls_id in zip(boxes.xyxy, boxes.id, cls_list):
                    bx1, by1, bx2, by2 = map(int, box)
                    tid = int(tid)
                    sinif_adi = (
                        model.names.get(int(cls_id), "arac")
                        if cls_id is not None else "arac"
                    )

                    cx = (bx1 + bx2) // 2
                    cy = by2
                    wx, wy = piksel_to_metre(cx, cy, matrix)

                    # Yön Belirleme
                    if tid in onceki_cy and tid not in hizlar:
                        onc = onceki_cy[tid]

                        asagi_1 = onc < cizgi1_y <= cy
                        asagi_2 = onc < cizgi2_y <= cy
                        yukari_2 = onc > cizgi2_y >= cy
                        yukari_1 = onc > cizgi1_y >= cy

                        yon = None
                        ilk_bilgi = None

                        if asagi_1:
                            giris_bilgi[tid] = (1, kare_no, wx, wy)
                        elif asagi_2 and tid in giris_bilgi and giris_bilgi[tid][0] == 1:
                            yon = "asagi"
                            ilk_bilgi = giris_bilgi[tid]

                        if yukari_2:
                            giris_bilgi[tid] = (2, kare_no, wx, wy)
                        elif yukari_1 and tid in giris_bilgi and giris_bilgi[tid][0] == 2:
                            yon = "yukari"
                            ilk_bilgi = giris_bilgi[tid]

                        if ilk_bilgi is not None:
                            _, ilk_kare, wx1, wy1 = ilk_bilgi
                            delta_kare = kare_no - ilk_kare
                            if delta_kare > 0:
                                sure_sn = delta_kare / fps
                                mesafe_m = ((wx - wx1) ** 2 + (wy - wy1) ** 2) ** 0.5
                                hiz_kmh = (mesafe_m / sure_sn) * 3.6
                                hizlar[tid] = hiz_kmh
                                ihlal = 1 if hiz_kmh > hiz_limiti else 0

                                yazici.writerow([
                                    kare_no,
                                    tid,
                                    sinif_adi,
                                    yon,
                                    round(mesafe_m, 2),
                                    round(sure_sn, 3),
                                    round(hiz_kmh, 2),
                                    ihlal,
                                ])

                    onceki_cy[tid] = cy

                    if tid not in hizlar:
                        renk = BEYAZ
                        yazi = f"ID {tid}"
                    else:
                        hiz = int(hizlar[tid])
                        yazi = f"ID {tid}  {hiz} km/s"
                        renk = KIRMIZI if hiz > hiz_limiti else YESIL

                    cv2.rectangle(frame, (bx1, by1), (bx2, by2), renk, 2)
                    cv2.circle(frame, (cx, cy), 4, renk, -1)
                    cv2.putText(
                        frame,
                        yazi,
                        (bx1, max(by1 - 8, 15)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        renk,
                        2,
                    )

            cv2.line(frame, (0, cizgi1_y), (w, cizgi1_y), MAVI, 2)
            cv2.line(frame, (0, cizgi2_y), (w, cizgi2_y), MAVI, 2)

            cv2.imshow("frame", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()