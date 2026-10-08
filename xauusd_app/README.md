# 🥇 XAUUSD Analiz Paneli

Altın (XAUUSD) için tek ekranda detaylı teknik analiz + işlem planı üreten Streamlit uygulaması.

* **4 saatlik analiz** her zaman yapılır (ana yön / büyük resim).
* Seçtiğin **giriş zaman dilimi** (M5 / M15 / M30 / H1) ayrıca analiz edilir (giriş zamanlaması).
* İkisi birleştirilip **giriş / stop / TP1-2-3 / risk-ödül / güven skoru** ve **Türkçe gerekçeli** planlar üretilir.
* Veri: **MT5 (Exness)** → olmazsa yfinance → olmazsa demo (uyarı ile).

> ⚠️ Karar destek aracıdır, yatırım tavsiyesi değildir. Kâr garantisi yoktur. Önce demo hesapta dene.

## Kurulum (Windows)

1. **Python 3.12** kur: https://www.python.org/downloads/ → kurulumda **"Add python.exe to PATH"** kutusunu işaretle.
2. Bu repoyu bilgisayarına indir (GitHub → Code → Download ZIP) ve klasöre çıkar.
3. **MT5'i aç** ve Exness hesabına giriş yap. `Görünüm → Market Watch` içinde altın sembolünün (XAUUSD / XAUUSDm) göründüğünden emin ol.
   MT5'te `Araçlar → Seçenekler → Uzman Danışmanlar → "Algoritmik ticarete izin ver"` işaretli olmalı.
4. `xauusd_app` klasöründeki **`run.bat`** dosyasına çift tıkla. İlk seferde paketleri kurar, sonra tarayıcıda panel açılır.

Panel açılmazsa tarayıcıya `http://localhost:8501` yaz.

## Ne analiz ediliyor?

| Grup | İçerik |
|---|---|
| Trend | EMA 20/50/200 dizilimi, EMA200 konumu, EMA eğimi, Supertrend, Ichimoku, ADX/DI |
| Yapı | HH/HL/LH/LL, BOS, CHoCH |
| Momentum | RSI, MACD, Stokastik, CCI |
| Volatilite | ATR, Bollinger (%B, sıkışma tespiti) |
| Hacim | OBV (tick hacim), günlük VWAP |
| Formasyon | Mum formasyonları (yutan, pin bar, sabah/akşam yıldızı, doji, iç mum, marubozu), RSI/MACD uyumsuzluğu, çift tepe/dip, likidite avı, FVG |
| Seviyeler | Swing kümeleme, önceki gün/hafta/ay H-L, pivot, Fibonacci, EMA50/200, Kijun, 50$/100$ psikolojik seviyeler (her seviyeye 0-10 güç puanı) |

Her gösterge -1…+1 puan alır, ağırlıklarla birleştirilip -100…+100 skor çıkar. Planın **güven skoru**; 4H/giriş TF uyumu, piyasa yapısı, RSI aşırılığı, mum/uyumsuzluk onayı, karşı seviyeye yakınlık gibi etkenlerle hesaplanır ve her etken ekranda gerekçe olarak yazılır. Güven < %62 ise karar **BEKLE** olur.

## Dosyalar

```
app.py             Streamlit arayüzü
core/data.py       MT5 / yfinance / demo veri
core/indicators.py İndikatörler
core/levels.py     Destek-direnç motoru
core/patterns.py   Formasyonlar
core/analysis.py   Puanlama (tek zaman dilimi)
core/plan.py       İşlem planı + lot hesabı
core/charts.py     Grafikler
tests/             Testler (python -m pytest tests)
```

## Notlar

* MT5 hesabı **şifresiz** kullanılır: kod, açık ve girişli terminale bağlanır; şifre saklanmaz.
* Lot hesabı: 1 lot = 100 ons, yani 1$ fiyat hareketi = 100$ (lot başına). Broker/hesap türüne göre kontrol et.
* Hacim, MT5'in **tick hacmi**dir (gerçek hacim değil).
* Demo veri (sentetik) yalnızca arayüzü denemek içindir, gerçek fiyat değildir.
