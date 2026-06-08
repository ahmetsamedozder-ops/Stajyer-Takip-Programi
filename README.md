# 🎓 Stajyer Günlük Takip ve Onay Sistemi

Maltepe Üniversitesi Meslek Yüksekokulu Bilgisayar Programcılığı Programı bitirme projesi.

Stajyer günlük aktivitelerini dijital ortamda takip eden, şirket tarafından onaylanan ve akademisyen tarafından yönetilen web tabanlı bir sistem.

---

## 🚀 Özellikler

### Stajyer
- Günlük aktivite girişi (tarih + açıklama)
- Aktivite düzenleme ve silme (sadece beklemedeyken)
- Devam kaydı girişi (giriş/çıkış saati)
- Aktivite durumlarını takip etme (Beklemede / Onaylandı / Reddedildi)
- PDF staj sertifikası indirme
- İstatistik kartları (toplam gün, saat, onaylanan aktivite)

### Şirket
- Bekleyen aktiviteleri onaylama / reddetme
- Bekleyen devam kayıtlarını onaylama / reddetme
- 8 kriterli staj değerlendirme formu (staj bitişinden sonra)
- Profil düzenleme

### Akademisyen (Admin)
- Stajyer ve şirket ataması oluşturma / düzenleme / silme
- Tüm stajyerlerin aktivite istatistiklerini görüntüleme
- Stajyer detay sayfası (aktiviteler, devam kayıtları, değerlendirme)
- Stajyer bazlı detaylı PDF rapor indirme

---

## 🛠 Teknolojiler

| Katman | Teknoloji |
|--------|-----------|
| Backend | Python, Flask, SQLAlchemy |
| Veritabanı | SQLite |
| Frontend | Bootstrap 5, Font Awesome |
| Auth | Flask-Login |
| Migration | Flask-Migrate (Alembic) |
| PDF | ReportLab |

---

## ⚙️ Kurulum

### Gereksinimler
- Python 3.11+
- pip

### Adımlar

```bash
# 1. Repoyu klonla
git clone https://github.com/kullanici_adi/stajyer-takip.git
cd stajyer-takip

# 2. Sanal ortam oluştur
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. Bağımlılıkları yükle
pip install -r requirements.txt

# 4. .env dosyası oluştur
echo "SECRET_KEY=gizli-anahtar-buraya" > .env

# 5. Veritabanını oluştur
flask db upgrade

# 6. Uygulamayı başlat
python run.py
```

Uygulama `http://127.0.0.1:8000` adresinde çalışacaktır.

---

## 👤 Varsayılan Admin Hesabı

Uygulama ilk çalıştırıldığında otomatik olarak admin hesabı oluşturulur:

| Alan | Değer |
|------|-------|
| Email | admin@gmail.com |
| Şifre | 123456 |

> ⚠️ Canlı ortamda şifreyi değiştirin.

---

## 📋 Kullanım Akışı

1. **Admin** sisteme giriş yapar
2. **Admin** stajyer ile şirketi eşleştirir (staj ataması oluşturur)
3. **Stajyer** kendi hesabıyla giriş yaparak günlük aktivite ve devam kaydı girer
4. **Şirket** aktiviteleri ve devam kayıtlarını onaylar / reddeder
5. Staj tamamlandığında **Şirket** 8 kriterli değerlendirme formunu doldurur
6. **Admin** stajyer bazlı PDF rapor indirebilir

---

## 📁 Proje Yapısı

```
Stajyer-Takip-Programi/
├── app/
│   ├── __init__.py          # Uygulama fabrikası
│   ├── models.py            # Veritabanı modelleri
│   ├── routes.py            # Tüm route'lar
│   ├── static/css/          # CSS dosyaları
│   └── templates/           # HTML şablonları
│       ├── base.html
│       ├── index.html
│       ├── auth/
│       ├── intern/
│       ├── company/
│       └── admin/
├── migrations/              # Veritabanı migration dosyaları
├── config.py                # Uygulama konfigürasyonu
├── run.py                   # Uygulama başlatma
├── requirements.txt         # Bağımlılıklar
└── .env                     # Gizli anahtarlar (git'e eklenmez)
```

---

## 🗄 Veritabanı Modelleri

| Model | Açıklama |
|-------|----------|
| User | Kullanıcı hesapları (stajyer, company, admin) |
| Stajyer | Stajyer profil bilgileri |
| Company | Şirket profil bilgileri |
| Internship | Staj atamaları |
| DailyActivity | Günlük aktivite kayıtları |
| Attendance | Devam kayıtları |
| EvaluationLetter | Staj değerlendirme formları |

---

## 🔒 Güvenlik

- Rol bazlı erişim kontrolü (stajyer, company, admin)
- Şifreler hash'lenerek saklanır (Werkzeug)
- Admin hesabı yalnızca sistem tarafından oluşturulur, kayıt formu üzerinden admin oluşturulamaz
- Session 30 gün boyunca geçerlidir

---

## 📄 Lisans

Bu proje Maltepe Üniversitesi bitirme projesi kapsamında geliştirilmiştir.
