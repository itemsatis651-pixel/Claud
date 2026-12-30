# BIST Swing Sistemi (Midas'ta elle işlem için)

**Yatırım tavsiyesi değildir.** Kural tabanlı bir karar destek aracıdır;
emirleri sen verirsin, sorumluluk sende.

Sistem üç parçadan oluşur:

1. **Tarama** – hangi hisselere bakılacağını TradingView tarayıcısı seçer (temel + teknik ön eleme).
2. **Sinyal** – `bist_swing_strategy.pine` günlük grafikte AL / TUT / SAT / BEKLE der.
3. **Uygulama** – sinyali ertesi sabah Midas'tan elle girersin.

## 1. Telefona kurulum (Android, bir kereye mahsus)

Pine Script kodu TradingView **uygulamasından eklenemez**, tarayıcıdan eklenir:

1. Chrome'da `tradingview.com` aç, giriş yap (ücretsiz hesap yeter).
2. Chrome menüsü (⋮) → **Masaüstü sitesi**'ni işaretle.
3. Herhangi bir BIST hissesinin grafiğini aç (ör. `BIST:THYAO`), zaman dilimini **1G** yap.
4. Alttaki **Pine Editor** sekmesini aç, içindekini sil,
   `bist_swing_strategy.pine` dosyasının tamamını yapıştır.
5. **Kaydet** → **Grafiğe ekle**.
6. Artık TradingView Android uygulamasında da görünür:
   Göstergeler → **Komut dosyalarım** → *BIST Swing v1*.

Kod derlenirken hata verirse hata satırını bana yaz, düzeltirim (kod
TradingView'de henüz çalıştırılarak denenmedi).

## 2. Tarama (haftada 1, hafta sonu)

TradingView uygulaması → **Tarayıcı (Screener)** → Piyasa: **Türkiye**. Filtreler:

| Filtre | Değer | Neden |
|---|---|---|
| F/K (P/E) | 0 – 15 | Kâr eden ve pahalı olmayan |
| PD/DD (P/B) | < 3 | Defter değerine göre makul |
| Özsermaye kârlılığı (ROE) | > %25 | Enflasyon üstü kârlılık |
| Borç / Özsermaye | < 1.5 | Aşırı borçlu değil |
| Ort. hacim (30g) x fiyat | yüksek olanlar | Sığ hisseden uzak dur |
| Fiyat | > SMA 200 | Yükselen trendde |

Çıkan listeden 15–25 hisseyi bir **izleme listesine** ekle. Sinyal sadece bu listede aranır.

## 3. Günlük rutin (akşam, seans kapandıktan sonra ~18:15, 5–10 dk)

1. İzleme listesindeki hisseleri sırayla aç, sağ üstteki panele bak.
2. **AL** yazıyorsa: paneldeki *Stop* ve *Önerilen lot* değerlerini not al.
3. Elindeki hisselerde **SAT** yazıyorsa: ertesi sabah sat.
4. **TUT / BEKLE**: hiçbir şey yapma.

Ertesi sabah (10:00 açılış) Midas'ta:

- AL sinyali → not ettiğin lot kadar al. Hisse açılışta sinyal kapanışının
  **%3'ünden fazla yukarıda** açıldıysa alma (kovalamak yok).
- Alır almaz Midas'ta paneldeki *Stop* fiyatına **zarar durdur emri** koy
  (ya da fiyat alarmı kur). Stop çizgisi yükseldikçe emri de yukarı taşı,
  asla aşağı çekme.

## 4. Kurallar (değişmez)

- İşlem başı risk: sermayenin **%1**'i (panel lotu buna göre hesaplar).
- Tek hissede en fazla sermayenin **%20**'si, aynı anda en fazla **5 hisse**.
- XU100, 50 günlük ortalamasının altındaysa **yeni alım yok**.
- Sinyal yoksa işlem yok. Haber, tüyo, "kaçırıyorum" hissi sinyal değildir.
- Stop'a gelen satılır; ortalama düşürmek yok.
- Bilanço açıklanacağı gün yeni pozisyon açma.

## 5. Panel ne diyor?

| Satır | Anlamı |
|---|---|
| SİNYAL | AL (yarın al) · TUT (pozisyondasın, devam) · SAT (yarın sat) · BEKLE |
| Trend | Kapanış > EMA200 ve EMA50 > EMA200 |
| Kırılım 20g | Kapanış son 20 günün zirvesini geçti mi |
| Hacim | Bugünkü hacim / 20 günlük ortalama (≥1.5 olmalı) |
| RSI | 75 altı olmalı (aşırı şişmişi alma) |
| XU100 | Endeks 50 günlük ortalamasının üstünde mi |
| TEMEL SKOR | F/K, PD/DD, ROE, HBK büyümesi, Borç/Öz – 5'te en az 3 |
| Stop | Zarar durdur seviyesi |
| Önerilen lot | %1 risk kuralına göre alınacak adet |

Not: paneldeki TUT/SAT, stratejinin kendi sanal pozisyonuna göredir. Sen o
sinyalde almadıysan dikkate alma; aldıysan birebir takip et.

## 6. Bilinen sınırlamalar

- Ayarlar hiçbir veriye göre optimize edilmedi. Canlı paraya geçmeden önce
  Strategy Tester'da en az 10–15 hissede sonuçlara bak ve ilk 1–2 ay küçük tutarla dene.
- Bankalarda/holdinglerde bazı temel veriler boş gelir ("veri yok") ve
  skoru düşürür. Bu hisseler için ayarlardan *Min temel skor*'u 2 yapabilirsin.
- Enflasyon muhasebesi nedeniyle bilanço rakamları dönemler arası tutarsız olabilir.
- Tavan/taban (±%10) günlerinde emir gerçekleşmeyebilir.
- Midas'ta komisyon sıfır olsa da alış-satış fiyat farkı (spread) vardır;
  backtest bunu küçük bir slipaj ile yaklaşık hesaplar.
