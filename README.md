# L4D2 Sunucu Bulucu

**English:** [README.en.md](README.en.md)

Left 4 Dead 2 sunucularını Steam'in resmi listesinden çeker, senin seçtiğin
filtrelere göre süzer ve her sunucunun ping'ini **kendi bilgisayarından**
ölçer. Oyundaki sunucu tarayıcısında boğulmadan, gerçek oyuncusu olan,
modsuz, sana yakın Versus sunucularını birkaç saniyede bulursun.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/ekran-goruntusu-koyu.png">
  <img alt="Programın ekran görüntüsü" src="docs/ekran-goruntusu.png">
</picture>

- Yalnızca Python'un kendi kütüphaneleri: **ek kurulum yok**, pip yok
- Windows 11 için yazıldı; Linux ve macOS'ta da çalışır
- API anahtarın diske **yazılmaz**, yalnızca Steam'e HTTPS ile gider
- **Türkçe / İngilizce** arayüz, **açık / koyu** tema (Windows'un temasına
  kendiliğinden uyar)
- Filtre seçimlerin, dil, tema ve pencere boyutu bir sonraki açılışta
  hatırlanır

## Hızlı başlangıç (Windows)

1. **Python'u kur** (bir kerelik, yaklaşık 2 dakika). Aşağıda anlatılıyor.
2. **Programı indir:** sağdaki **Releases** → en son sürüm → **Source code (zip)**.
   ZIP'i bir klasöre çıkar.
3. **Steam API anahtarı al** (ücretsiz). Aşağıda anlatılıyor.
4. `L4D2 Sunucu Bulucu.pyw` dosyasına **çift tıkla**, anahtarı yapıştır, **Ara**'ya bas.

## Python kurulumu

Program Python ile yazıldı; çalışması için bilgisayarında **Python 3.8 veya
üstü** olmalı. Python ücretsizdir ve resmi sitesinden kurulur. Python'u daha
önce kurduysan bu bölümü atla.

### Windows

1. <https://www.python.org/downloads/> adresine git.
2. Sayfadaki büyük indirme düğmesinin altında **"standalone installer"** (tek
   parça kurulum dosyası) bağlantısı var; ona tıklayıp dosyayı indir.
   (`python-3.xx.x-amd64.exe` gibi bir adı olur.)
3. İndirdiğin dosyayı çalıştır ve ilk ekranda **Install Now**'a bas.
   Başka bir ayarı değiştirmen gerekmiyor: programın ihtiyaç duyduğu pencere
   kütüphanesi (Tcl/Tk) ve `.pyw` dosyalarını çift tıklayınca açan
   ilişkilendirme varsayılan olarak kurulur.
4. "Setup was successful" yazınca **Close**'a bas. Bitti; bilgisayarı yeniden
   başlatman gerekmez.

<details>
<summary>Büyük indirme düğmesiyle ("Python install manager") kurmak istersen</summary>

python.org artık yeni bir kurulum aracı da öneriyor (**Python install
manager**; Microsoft Store'da da var). Bu yolu seçersen kurulumdan sonra
**bir kez** şunu yapman gerekir, yoksa Python'un kendisi henüz inmemiş olur:

1. Başlat menüsünde **Terminal** (ya da PowerShell) yazıp aç.
2. `python` yazıp Enter'a bas. Araç en son Python sürümünü indirip kurar;
   soru sorarsa `Y` ile onayla.
3. `>>>` işaretini görünce `exit()` yazıp Enter'a bas ve pencereyi kapat.

Bundan sonra `.pyw` dosyasına çift tıklamak yeterli.
</details>

### Linux / macOS

Python genelde yüklü gelir. Linux'ta pencere kütüphanesi ayrı paket olabilir:
Debian/Ubuntu `sudo apt install python3-tk`, Fedora
`sudo dnf install python3-tkinter`. macOS'ta Python'u python.org'dan kurmak
en sorunsuz yoldur.

## İndirme

Sağdaki **Releases** bölümünden en son sürümü aç ve **Source code (zip)**
dosyasını indir (ya da sayfanın üstündeki yeşil **Code** düğmesi →
**Download ZIP**). ZIP'i bir klasöre çıkar. Klasörde şu iki dosya
**birlikte** durmalı:

| Dosya | Ne işe yarar |
|---|---|
| `L4D2 Sunucu Bulucu.pyw` | Başlatıcı. Çift tıklarsın, konsol penceresi açılmaz. |
| `l4d2_bul.py` | Programın kendisi. |

## Steam Web API anahtarı alma

**Neden anahtar gerekiyor?** Steam, sunucu listesini yalnızca bir Web API
anahtarıyla veriyor; eskiden anahtarsız çalışan liste servisini (master
server) Valve kapattı. Program anahtarı yalnızca bu listeyi almak için
kullanır. İstersen işin bitince anahtarı aynı sayfadan iptal edebilirsin.

1. Steam'e giriş yapıp <https://steamcommunity.com/dev/apikey> adresine git.
2. "Domain Name" kutusuna herhangi bir şey yazabilirsin (ör. `localhost`).
3. Çıkan 32 karakterlik kodu kopyala.

> [!WARNING]
> **API anahtarını kimseyle paylaşma.** Dolandırıcılar Steam API anahtarlarını
> takas (trade) tekliflerini değiştirmek için kullanıyor. Biri senden anahtar
> isterse verme. Anahtarın sızdığından şüphelenirsen aynı sayfadan iptal edip
> yenisini alabilirsin.

İstersen anahtarı `STEAM_API_KEY` ortam değişkenine koyabilirsin; program
açılınca kutu kendiliğinden dolar.

## Çalıştırma

**Windows:** `L4D2 Sunucu Bulucu.pyw` dosyasına çift tıkla.

Masaüstünden açmak istersen dosyayı **kopyalama**, kısayolunu oluştur:
dosyaya sağ tıkla → (Windows 11'de önce *Daha fazla seçenek göster*) →
**Gönder** → **Masaüstü (kısayol oluştur)**. Başlatıcıyı tek başına başka bir
yere kopyalarsan `l4d2_bul.py`'yi bulamaz ve bunu bir uyarı kutusuyla söyler.

**Linux / macOS:**

```sh
python3 "L4D2 Sunucu Bulucu.pyw"
```

**Hataları görmek için** (konsollu çalıştırma):

```sh
py l4d2_bul.py        # Windows
python3 l4d2_bul.py   # Linux / macOS
```

## Kullanım

1. API anahtarını en üstteki kutuya yapıştır. Kutu anahtarı `•••` ile gizler.
2. Filtreleri seç: **yeşil düğme = açık**. Sayı ve metin kutularını doldur.
3. **Ara**'ya bas. Program önce Steam'den listeyi alır, sonra adaylara ping atar.
4. Bir satıra **çift tıkla** ya da **connect komutunu kopyala** düğmesine bas;
   oyunda konsolu (`~`) açıp yapıştır. Ya da **Steam ile bağlan** düğmesine bas.

Sütun başlığına tıklayınca tablo o sütuna göre sıralanır. **Varsayılanlara
dön** düğmesi filtreleri, pano seçeneklerini, sıralamayı ve pencere boyutunu
baştaki haline getirir (API anahtarına, dil ve tema seçimine dokunmaz).

### Dil ve tema

Sağ üst köşede:

- **English / Türkçe** düğmesi arayüzün dilini anında değiştirir. İlk açılışta
  Windows'un dili Türkçeyse ya da konumun Türkiye ise Türkçe, değilse
  İngilizce açılır.
- **Tema: Sistem / Açık / Koyu.** *Sistem* seçiliyken program Windows'un
  "Uygulama modu" ayarına uyar (Ayarlar → Kişiselleştirme → Renkler) ve bu
  ayar değişirse kendini birkaç saniye içinde günceller. Linux ve macOS'ta
  *Sistem* açık tema demektir; koyu tema elle seçilebilir.

Uyarı ve onay kutuları işletim sisteminin kendi pencereleri olduğu için koyu
temada da açık renkli görünebilir.

## Filtreler

| Filtre | Başta | Ne yapar |
|---|---|---|
| Sunucu kapasitesi tam olarak | Açık, 8 | Yalnızca bu kapasitedeki sunucular (ör. 4v4 Versus için 8) |
| En az gerçek oyuncu (bot hariç) | Açık, 1 | Botlar sayılmaz; boş sunucular elenir |
| En yüksek ping (ms) | Açık, 150 | Bu değerin üstündeki sunucular gizlenir |
| Sunucu adında şu geçsin | Kapalı | Sunucu adında bu metin geçenler (büyük/küçük harf fark etmez) |
| Sadece Versus modu | Kapalı | Etiketinde ya da adında "versus" geçenler |
| Dolu sunucuları gizle | Açık | Gerçek oyuncu sayısı kapasiteye ulaşmış olanlar gizlenir |
| Valve'ın resmi sunucularını gizle | Açık | Valve'ın kendi sunucuları (tahmini, aşağıya bak) |
| Sadece orijinal haritalar (modsuz) | Açık | `c1m1_hotel` gibi oyunun kendi haritaları |
| Şifreli sunucuları gizle | Açık | Şifre isteyen sunucular |
| Yanıt vermeyen sunucuları gizle | Açık | Ping'e cevap vermeyen sunucular |
| Sadece VAC korumalı sunucular | Kapalı | Yalnızca VAC korumalı sunucular |

## Güvenlik ve gizlilik

- **API anahtarı diske yazılmaz,** loglanmaz ve hata mesajlarında görünmez.
  Her açılışta kutuya yapıştırırsın (ya da ortam değişkeninden gelir).
  Anahtar program açık olduğu sürece bellekte durur; program kapanınca gider.
- Anahtar **yalnızca** `api.steampowered.com` adresine **HTTPS** ile gider.
  Sertifika doğrulanır, yönlendirmeler reddedilir; anahtar başka bir adrese
  sızamaz.
- Program yalnızca iki yerle konuşur: Steam Web API (HTTPS) ve listedeki oyun
  sunucuları (ping için UDP). Ping yalnızca genel (public) IPv4 adreslerine
  atılır; yerel ağına paket gönderilmez.
- Sunuculardan gelen isim ve harita gibi metinler güvenilmez kabul edilir:
  kontrol karakterleri temizlenir, uzunlukları sınırlanır.
- **Pano:** "Panoyu otomatik temizle" açıksa, anahtarı yapıştırdıktan kısa bir
  süre sonra pano temizlenir. Bu yalnızca panoda hâlâ anahtar duruyorsa olur;
  başka bir şey kopyaladıysan ona dokunulmaz.
- **Pano geçmişi (Win+V):** "Pano geçmişini de temizle" açıksa Windows pano
  geçmişindeki **sabitlenmemiş bütün öğeler** silinir, yalnızca anahtar değil.
  Sabitlediğin öğeler kalır. Bu seçenek başta kapalıdır.
- **Ayar dosyası:** Filtre seçimlerin, tablo sıralaması, dil, tema ve pencere
  boyutu `%APPDATA%\L4D2-Sunucu-Bulucu\ayarlar.json` dosyasına kaydedilir (Linux /
  macOS: `~/.config/l4d2-sunucu-bulucu/ayarlar.json`). API anahtarı bu dosyaya
  **asla** yazılmaz. Dosya bozulursa program varsayılanlarla açılır.

## Bilinen sınırlar

- **Ping yaklaşıktır.** Program aynı anda 64 sunucuya sorgu atar; bu sırada
  ölçülen değer gerçek oyun içi ping'den birkaç ms farklı olabilir.
- **Valve resmi sunucu tespiti tahminidir.** Valve'ın bilinen IP aralıklarına ve
  resmi sunucuların ad kalıbına ("Valve Left4Dead 2 … Server (srcds…)")
  bakar. Valve ikisini birden değiştirirse bazı resmi sunucular gözden kaçabilir.
- Steam tek seferde en fazla 20.000 sunucu döndürür; filtreler daha sonra
  uygulanır. Ping en kalabalık 1.500 adaya atılır. Bu sınırlara ulaşılırsa
  durum çubuğunda yazar.

## Sorun giderme

| Belirti | Çözüm |
|---|---|
| "l4d2_bul.py bu dosyanın yanında bulunamadı" | İki dosya aynı klasörde olmalı. Masaüstüne kopyalamak yerine kısayol oluştur ([Çalıştırma](#çalıştırma)). |
| "Tkinter bulunamadı" | Python kurulumunu yeniden çalıştır → **Modify** → "tcl/tk and IDLE" işaretli olsun; Linux'ta `python3-tk` paketini kur. |
| "Steam anahtarı reddetti (HTTP 401/403)" | Anahtarı eksiksiz yapıştırdığından emin ol; gerekirse yeni anahtar al. |
| "Çok sık istek gönderildi" | Biraz bekleyip tekrar ara. |
| "Ayarlar okunamadı, varsayılanlar kullanılıyor." | Ayar dosyası bozulmuş; program bir sonraki kapanışta yenisini yazar. |
| Hiç sonuç yok | Filtreleri gevşet: "En yüksek ping"i artır ya da "Sunucu kapasitesi tam olarak"ı kapat. |
| Çift tıklayınca dosya Not Defteri'nde açılıyor ya da Windows "nasıl açmak istersiniz" diye soruyor | Python kurulu değil ya da `.pyw` dosyaları Python'a bağlı değil. [Python kurulumu](#python-kurulumu) adımlarını yap. Python kuruluysa: dosyaya sağ tıkla → **Birlikte aç** → **Başka bir uygulama seç** → listeden **Python** (ya da *pythonw*) → **Her zaman**. |
| Çift tıklayınca bir şey olmuyor | Dosyanın olduğu klasörde adres çubuğuna `cmd` yazıp Enter'a bas, açılan pencerede `py l4d2_bul.py` yazıp hata mesajına bak. `py` tanınmıyorsa Python kurulu değildir. |

## Lisans

[MIT](LICENSE) © 2026 Syphanx

Bu proje Valve Corporation ile bağlantılı değildir ve Valve tarafından
desteklenmez. Left 4 Dead 2 ve Steam, Valve Corporation'ın ticari
markalarıdır.
