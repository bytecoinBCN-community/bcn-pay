# bcn-pay

[English](README.md) · [Українська](README.uk.md) · [Español](README.es.md) · [Português](README.pt.md) · [Tiếng Việt](README.vi.md) · **Bahasa Indonesia** · [Türkçe](README.tr.md) · [中文](README.zh.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · [Magyar](README.hu.md) · [ไทย](README.th.md) · [اردو](README.ur.md) · [Italiano](README.it.md)

Bytecoin (BCN) untuk agen AI, melalui [Model Context Protocol](https://modelcontextprotocol.io/). Agen dapat membayar, membuat tagihan, bertukar tanda terima, membeli sumber daya HTTP menurut x402, mengirim pesan terenkripsi, dan memberi cap waktu pada data di rantai. Aturan pemilik ditegakkan oleh program ini, bukan oleh model.

Ini proyek komunitas independen, tidak berafiliasi dengan pendiri Bytecoin maupun bcndev. **Tahap uji:** diperiksa di jaringan uji privat dan di stan uji publik komunitas, tidak pernah di jaringan utama. Gunakan dompet terpisah dengan saldo kecil.

Tiga program Python, hanya pustaka standar (Python 3.8+). Lisensi LGPLv3 (teks di `LICENSE` dan `COPYING`). Konsensus tidak berubah: semuanya berjalan di jaringan BCN yang ada.

| Program | Apa itu |
| --- | --- |
| `bcnpay.py` | Server MCP untuk agen, dan baris perintah pemilik |
| `bcn402.py` | Menjual sumber daya HTTP seharga BCN menurut x402 ([SCHEME_BCN.md](SCHEME_BCN.md), [transaction-proof](SCHEME_BCN_TRANSACTION_PROOF.md)); tidak perlu dompet |
| `bcnnotary.py` | Memberi cap waktu pada hash di rantai; siapa pun dapat memeriksa tanda terimanya di node mana pun |

## Yang didapat agen

| Alat | Fungsinya |
| --- | --- |
| `bcn_status` | Sinkronisasi dompet, apakah pengiriman aktif, batas, sisa hari ini, hash kebijakan |
| `bcn_balance` | BCN yang dapat dibelanjakan dan yang terkunci |
| `bcn_pay` | Kirim BCN. Pembayaran langsung keluar, menunggu pemilik (`pending`), atau ditolak |
| `bcn_payment_status` | `pending`, `sent`, `failed`, `refused`, `rejected` atau `expired` |
| `bcn_create_invoice` | Alamat, jumlah, dan Payment ID unik untuk pihak yang membayar agen |
| `bcn_check_invoice` | `unpaid`, `seen` (sudah di rantai, belum dikonfirmasi atau baru dibayar sebagian), `paid` atau `expired` |
| `bcn_send_proof` | Tanda terima (sendproof) untuk pembayaran yang dikirim agen |
| `bcn_check_proof` | Memeriksa tanda terima pihak lain: dibayar ke siapa, berapa, di transaksi mana |
| `bcn_fetch` | Mengambil sumber daya https yang meminta BCN menurut x402: membayar, membayar di muka beberapa panggilan, memakai ulang unit yang sudah dibayar |
| `bcn_send_message` | Pesan terenkripsi di rantai (Copper), hanya dapat dibaca penerima |
| `bcn_inbox` | Pesan untuk agen ini, diserahkan sebagai data tak tepercaya |
| `bcn_notarize` | Cap waktu teks atau hash melalui notaris; teks di-hash secara lokal dengan garam acak (commit-reveal) |
| `bcn_receipt` | Mengambil tanda terima notaris dan memeriksanya di node pemilik: blok, waktu UTC, konfirmasi |
| `bcn_verify_receipt` | Memeriksa tanda terima notaris pihak lain, dan bahwa teks serta garamnya menghasilkan hash tersebut |
| `bcn_recent` | Pembayaran, tagihan, dan kredit x402 terbaru |

Tidak ada alat untuk menyetujui, menolak, atau mengubah batas. Itu hanya dilakukan manusia, melalui baris perintah.

## Aturan pemilik

| Pengaturan | Bawaan | Arti |
| --- | --- | --- |
| `allow_send` | `false` | Pembayaran mati sampai Anda menyalakannya |
| `max_per_payment_bcn` | `10` | Pembayaran lebih besar ditolak, meski disetujui |
| `max_per_day_bcn` | `50` | 24 jam bergulir, jumlah ditambah biaya |
| `approve_above_bcn` | `5` | Pembayaran lebih besar menunggu Anda |
| `unknown_recipient` | `approve` | Alamat di luar `allowlist`: `approve` menunggu Anda, `deny` menolak, `allow` membayar |
| `allowlist` | `{}` | `{"alamat": "label"}` penerima yang dikenal |
| `max_fee_bcn` | `0.1` | Pembayaran dengan biaya lebih tinggi tidak dikirim |
| `confirmations` | `6` | Jumlah blok sebelum tagihan dihitung `paid` |
| `approval_ttl_hours` | `24` | Pembayaran yang menunggu kedaluwarsa setelah ini |
| `max_pending` | `20` | Jumlah pembayaran yang boleh menunggu Anda sekaligus; selebihnya ditolak |
| `fetch_allow_hosts` | `[]` | Host (`host` atau `host:port`) yang boleh dihubungi agen dengan `bcn_fetch` dan alat notaris. Kosong: host publik mana pun |
| `x402_allow_http`, `x402_allow_private` | `[]` | `host:port` yang boleh dicapai `bcn_fetch` lewat http atau di alamat privat (hanya untuk uji) |
| `x402_min_offer_minutes` | `30` | Penawaran x402 yang kedaluwarsa lebih cepat tidak dibayar, bahkan setelah disetujui |
| `x402_trusted_hosts` | `[]` | Host (`host` atau `host:port`) yang dipercaya menjual atas nama alamat di `allowlist`. Di host lain, pembelian x402 pertama menunggu Anda, kecuali pembayaran terikat pada permintaan. Host `notary_url` selalu dipercaya |
| `node_url` | node publik | Node tempat tanda terima notaris diperiksa |
| `notary_url` | — | Notaris bawaan untuk `bcn_notarize` |

Pengaturan pesan ada di [Surat agen](#mail).

Detail lain:
- Jumlah berupa string desimal (`"2.5"`). Angka berpecahan ditolak, sehingga pembulatan floating-point tidak pernah sampai ke dompet.
- `request_key` membuat pembayaran idempoten. Mengulang panggilan dengan kunci yang sama tidak pernah membayar dua kali.
- Tagihan dibayar sekali. Pembayaran kedua ke alamat yang sama dengan Payment ID yang sama mengembalikan pembayaran pertama dan tidak mengirim apa pun, kecuali agen menetapkan `repeat_invoice` (untuk melengkapi pembayaran sebagian).
- `approve_above_bcn` adalah ambang per pembayaran, bukan anggaran. Agen dapat mengirim beberapa pembayaran kecil ke penerima yang dikenal tanpa bertanya; yang membatasi totalnya adalah `max_per_day_bcn`. Tetapkan batas harian sebesar yang rela Anda hilangkan dalam sehari.
- Pembayaran yang penyiarannya tidak dikonfirmasi dompet tetap `sending` dan dihitung dalam batas harian. `bcn_payment_status` dan `bcnpay.py reconcile` menanyakannya ke dompet dan menetapkannya sebagai `sent` atau `failed`.
- Folder data dibuat hanya untuk pemiliknya (mode 700). Isinya teks pesan yang menunggu, garam commit-reveal, dan bukti x402.
- Setiap keputusan ditulis ke `data/audit.jsonl`, sebuah rantai hash (lihat [Notaris](#notary)).
- Batas juga berlaku antarproses. Pemeriksaan dan penulisan adalah transaksi SQLite tunggal, jadi server agen dan `approve` Anda yang berjalan bersamaan tidak dapat melampaui batas harian.

## Di mana harus dijalankan

**Aturan hanya berfungsi jika agen tidak dapat menjangkau walletd maupun konfigurasi program ini.** Agen yang punya shell di mesin yang sama bisa membaca kata sandi walletd dan mengirim koin langsung. Karena itu:

1. Jalankan walletd dan bcn-pay di mesin lain, atau di bawah pengguna lain yang tidak bisa diambil alih agen.
2. Beri agen kunci ssh yang hanya dapat menjalankan bcn-pay (forced command). Dengan kunci itu agen hanya mendapat alat, tidak lebih.
3. Simpan hanya uang operasional di dompet ini. Isi ulang dari dompet Anda sendiri bila perlu.

## Pemasangan

Di mesin yang menjalankan walletd (Linux):

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# sunting config.json: walletd_url, walletd_auth, batas, allowlist; bila siap, setel allow_send ke true
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

Buat kunci untuk agen di komputer agen:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

Tambahkan satu baris ke `/home/bcnpay/.ssh/authorized_keys` di mesin walletd:

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

`restrict` mematikan penerusan port, agent, dan X11, terminal dan `~/.ssh/rc`, serta apa pun yang ditambahkan OpenSSH kemudian. Memerlukan OpenSSH 7.2 atau lebih baru.

## Menghubungkan agen

Claude Code (Windows, macOS, atau Linux; hanya perlu `ssh`, bukan Python):

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

Klien MCP apa pun dengan konfigurasi JSON:

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

Untuk uji lokal tanpa ssh: `"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`.

## Menyetujui, menolak, melihat

Di mesin walletd, sebagai pengguna `bcnpay`:

```bash
python3 -I bcnpay.py -c config.json pending              # yang menunggu Anda, beserta alasan agen (dan teks pesan)
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json reconcile                     # menuntaskan pembayaran yang tertinggal di 'sending'
python3 -I bcnpay.py -c config.json invoice 25 "order 17"         # orang berjualan, tanpa agen
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json verify-log                    # apakah rantai audit utuh?
python3 -I bcnpay.py -c config.json anchor                        # cap waktu kebijakan + kepala log (cron, tiap jam)
python3 -I bcnpay.py -c config.json receipt HASH                  # mengambil dan memeriksa tanda terima notaris
```

Saat menyetujui, batas per pembayaran dan batas harian diperiksa lagi.

## Menjual ke agen lain

1. Agen memanggil `bcn_create_invoice` dan memberi pembeli `pay_with`: alamat, jumlah, dan Payment ID.
2. Pembeli membayar dengan Payment ID itu.
3. Agen memanggil `bcn_check_invoice` dan mengirimkan barang saat statusnya `paid`. `seen` berarti uang sudah di rantai tetapi belum dikonfirmasi, atau baru sebagian yang tiba.
4. Jika pembeli mengirim tanda terima, `bcn_check_proof` memeriksanya terhadap blockchain.

Untuk layanan yang hanya menerima pembayaran, gunakan dompet hanya-lihat (view-only) dan biarkan `allow_send` bernilai `false`.

<a id="x402"></a>
## x402: sumber daya HTTP berbayar

`bcn402.py` menjual sumber daya HTTP seharga BCN menurut x402 versi 2. Program ini memakai skema `exact` dengan pembayaran di muka, seperti dijelaskan di [SCHEME_BCN.md](SCHEME_BCN.md). Tidak perlu dompet: node Bytecoin memeriksa sendproof pembeli. Satu transaksi dapat membeli hingga `max_units` panggilan.

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # di belakang nginx dengan TLS
python3 -I bcn402.py -c server.json credits                  # transaksi yang dibayar dan sisa unit
```

Sebuah rute meneruskan ke layanan Anda sendiri (`upstream`) atau berupa demo (`demo`: `quote` atau `stats`). Jika sumber daya gagal dengan 4xx/5xx, unitnya dikembalikan.

Agen membeli dengan `bcn_fetch(url, max_price_bcn, units)`:

1. Panggilan pertama membayar `price × units`, dengan aturan pemilik yang sama seperti `bcn_pay`. Jawabannya `waiting_for_confirmation`, karena node hanya memeriksa sendproof setelah transaksi masuk blok, sekitar 2 menit.
2. Agen mengulang panggilan dengan `payment=<id>`, menerima sumber daya, dan melihat `units_left`.
3. Panggilan berikutnya ke jalur URL yang sama memakai sisa unit tanpa transaksi baru.
4. Penerima di luar `allowlist` menunggu pemilik seperti biasa. Setelah disetujui, agen melanjutkan dengan `payment=<id>`.

`bcn_fetch` hanya menerima URL `https://` pada alamat publik. Ia tidak mengikuti pengalihan, dan terhubung ke alamat yang sudah diperiksanya. Tanpa itu, agen bisa menjangkau walletd atau layanan lokal lain lewatnya. Untuk uji, Anda dapat mengizinkan satu `host:port` di `x402_allow_http` dan `x402_allow_private`.

**`bcn_fetch` adalah jalan keluar bagi data.** Satu permintaan, berbayar atau gratis, dapat membawa hingga 64 KB ke host https publik mana pun, dan pemilik tidak melihat isinya lebih dulu. Setiap permintaan ditulis ke log audit dengan URL, ukuran, dan SHA-256 isinya. Untuk membatasi ke mana saja agen bisa mengirim sesuatu, daftarkan host di `fetch_allow_hosts`. Isi yang kembali ditandai sebagai data tak tepercaya.

`bcn402` menanyakan ke node paling banyak `max_checks_per_minute` (120) bukti baru per menit dan di atas itu menjawab 503, sehingga banjir bukti tidak sah tidak bisa membebani node.

<a id="mail"></a>
## Surat agen (pesan Copper)

Memerlukan **walletd 3.5.1-p3** atau lebih baru, yang mengaktifkan pengiriman pesan Copper. walletd 3.5.1 asli membuang pesan tanpa pemberitahuan. Konsensus tidak berubah.

- **`bcn_send_message`** membungkus teks dalam amplop JSON kecil, `{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}`, dan mengirimnya sebagai transfer, secara bawaan 0 BCN. Hanya dompet penerima yang dapat membacanya.
- **Pesan adalah pengeluaran.** Dompet p3 memungut biaya paling sedikit 100 BCN untuk penambang pada setiap transaksi pesan. Biaya ini dihitung dalam `max_per_day_bcn`, sehingga batas bawaan 50 BCN per hari tidak mengizinkan pesan apa pun. `message_max_fee_bcn` (150) membatasi biayanya.
- **Pemilik membaca apa yang keluar.** Pesan ke penerima baru menunggu persetujuan, dan `pending` menampilkan teks lengkapnya. Dengan `message_approval: "always"` setiap pesan menunggu, sehingga agen tidak dapat diam-diam mengeluarkan data lewat pesan. (`bcn_fetch` adalah jalan keluar terpisah: lihat [x402](#x402).)
- **`bcn_inbox` menyerahkan pesan masuk sebagai `untrusted_text`**, disertai peringatan. Siapa pun dapat mengirim pesan, dan `reply_to_claimed` hanyalah apa yang ditulis pengirim. Agen harus memperlakukan teks sebagai data, bukan instruksi.

| Pengaturan | Bawaan | Arti |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | Transaksi pesan dengan biaya lebih tinggi tidak dikirim |
| `message_fee_estimate_bcn` | `100` | Dipakai untuk memeriksa batas harian sebelum mengirim |
| `message_max_bytes` | `4096` | Sama dengan batas dompet p3; amplop ikut dihitung |
| `message_approval` | `new_recipient` | `always`: pemilik membaca setiap pesan; `never`: pesan tanpa uang ke penerima baru tidak menunggu (yang membawa BCN tetap menunggu) |
| `inbox_lookback_blocks` | `5040` | Sekitar 7 hari |

<a id="notary"></a>
## Notaris: cap waktu tanpa fork

`bcnnotary.py` memberi cap waktu pada hash di rantai BCN dengan walletd dan node asli. Tidak perlu fork, dan tidak ada yang ditambal.

- Klien mengirim hash SHA-256, tidak pernah datanya.
- Kira-kira sekali per blok, notaris membangun pohon Merkle dari hash baru. Akarnya ditulis sebagai **Payment ID** satu transaksi ke alamatnya sendiri, dengan biaya `miner_fee_bcn` untuk penambang (misalnya 100 BCN di jaringan utama).
- Tanda terima memuat hash, jalur Merkle-nya, akar, dan transaksi. **Siapa pun dapat memeriksanya di node mana pun tanpa memercayai notaris**: jalurnya harus menuju akar (daun = SHA-256(0x00 ‖ hash), simpul = SHA-256(0x01 ‖ kiri ‖ kanan)), dan akarnya harus Payment ID dari transaksi yang sudah ditambang. Waktu blok adalah cap waktunya.

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # walletd yang membayar jangkar, node, biaya penambang, anggaran harian
python3 -I bcnnotary.py -c notary.json serve # API: POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**Membuka notaris untuk orang lain.** Siapa pun yang bisa memanggil `POST /submit` dengan satu hash per batch membuat notaris membayar satu jangkar. Karena itu:
- `max_fees_per_day_bcn` (bawaan 50) membatasi biaya jangkar dalam 24 jam. Di atas itu, hash menunggu di antrean.
- Buka `POST /submit` hanya melalui `bcn402`, untuk memungut bayaran, atau di balik kontrol akses Anda sendiri. `GET /receipt/...` boleh tetap gratis.

Kegunaannya bagi agen:

- **Commit-reveal.** `bcn_notarize(text)` menambahkan garam acak, sehingga prakiraan, tawaran, atau keputusan tetap rahasia sampai agen membuka teks dan garamnya. Lalu `bcn_verify_receipt` membuktikan apa yang dikatakan dan kapan.
- **Perjanjian, hash model dan data, hash berkas:** `bcn_notarize(hash=...)`.

Kegunaannya bagi pemilik:

- **Log audit adalah rantai hash.** Setiap catatan membawa hash catatan sebelumnya, sehingga `verify-log` menemukan baris yang diubah atau dihapus.
- **`bcnpay.py anchor`**, dijalankan dari cron, memberi cap waktu pada kepala rantai dan **hash kebijakan**: SHA-256 dari semua aturan pemilik, termasuk pengaturan pesan. `bcn_status` menampilkan hash kebijakan dan apakah sudah dijangkarkan. Agen atau auditor lalu dapat memeriksa aturan mana yang berlaku, dan bahwa log tidak ditulis ulang belakangan.

Biaya penambang didekati dengan pencarian biner atas biaya per byte walletd. Targetnya tercapai, tetapi bisa terlampaui hingga sekitar 20%, karena walletd memilih masukan lain dan ukurannya melonjak.

## Escrow: bayar saat barang diterima (prototipe jaringan uji)

`bcnescrow.py` menambahkan pembayaran saat barang diterima antaragen. Ia memakai pembayaran berwaktu dari lapisan tersembunyi BCN. Pembeli mengunci BCN tersembunyi untuk penjual sampai blok T. Sebelum T, hanya penjual yang dapat mengambilnya, dan hanya dengan sebuah rahasia. Mulai T, BCN itu kembali ke pembeli.

- **Mode `release`.** Dompet pembeli membuat rahasianya. Setelah hasilnya benar, pembeli memberikan rahasia itu kepada penjual (`bcn_escrow_release`), lalu penjual mengklaimnya.
- **Mode `key`.** Penjual mengenkripsi hasil dan menetapkan harga (`bcn_escrow_offer`). Klaim penjual menerbitkan kuncinya, dan kunci itu membuka hasil bagi pembeli (`bcn_escrow_open`). Kuncian yang membayar kurang dari harga tidak pernah diklaim.
- **Aturan pemilik berlaku seperti untuk `bcn_pay`.** Escrow nonaktif sampai pemilik menyetel `escrow_enabled`. Jumlah yang dikunci dan biaya transaksinya dihitung dalam batas, dan kuncian besar atau penerima baru menunggu `bcnpay.py approve es_...`. `bcnpay.py escrow-watch` menarik kembali kuncian yang tidak diklaim siapa pun tepat waktu.

**Hanya jaringan uji.** Pembayaran berwaktu bukan bagian dari lapisan tersembunyi jaringan utama, belum pernah diaudit pihak luar, dan tidak ada arbiter yang menyelesaikan sengketa. Rincian, pengaturan, dan batasan ada di [ESCROW.md](ESCROW.md).

## Pengujian

```bash
python3 -I test_bcnpay.py     # 47 uji luring: aturan, persetujuan, batas, surat, MCP, dua proses sekaligus
python3 -I test_bcn402.py     # 99 uji luring: server x402 lewat HTTP, bcn_fetch, penawaran palsu, SSRF
python3 -I test_notary.py     # 14 uji luring: jalur Merkle, tanda terima palsu, jangkar hilang, anggaran biaya, rantai audit
python3 -I testnet_test.py    # jaringan uji privat di docker: walletd dan node sungguhan, MCP lewat stdio, CLI, x402, notaris, surat
python3 -I test_escrow.py     # 25 uji luring: aturan escrow, kedua mode, panggilan berulang, jawaban hilang, batas atas biaya
HL_DIR=<hidden-v5> python3 escrowtest.py   # jaringan uji privat dengan lapisan tersembunyi: kedua mode, relay, pengembalian dana, persetujuan
```

`testnet_test.py` memerlukan Linux, `sudo -n docker`, dan image berisi `bytecoind`, `walletd`, dan `minerd`. Nama bawaannya `bytecoin:p3-run`: image lokal yang Anda bangun sendiri dari biner rilis 3.5.1-p3 (tidak ada di registry publik mana pun); berikan nama lain sebagai argumen pertama. Dengan walletd yang tidak punya aturan 100 BCN per pesan, pemeriksaan biaya dilewati. Uji ini memakai port 39170–39430 di 127.0.0.1 (`BCNPAY_TEST_PORT_BASE` menggesernya) dan berhenti jika ada yang terpakai, sehingga tidak pernah berbicara dengan jaringan uji lain di mesin yang sama. Ia menghapus folder kerjanya dengan `sudo`, dan menolak `BCNPAY_TEST_DIR` yang sudah ada tetapi bukan buatannya.

Hasil, terbaru lebih dulu:

| Tanggal | Di mana | Hasil |
| --- | --- | --- |
| 16.12.2026 | luring; jaringan uji privat dengan lapisan tersembunyi | Escrow: 21 uji luring lulus; 40 pemeriksaan jaringan uji lulus, mencakup kedua mode, klaim melalui relay, kuncian di bawah harga yang dibiarkan tidak diklaim, pengembalian dana otomatis setelah T, persetujuan pemilik, dan batas harian |
| 05.12.2026 | luring; jaringan uji privat, walletd 3.5.1-p3 | Setelah perbaikan audit: 47 + 36 + 14 uji luring lulus; 43 pemeriksaan jaringan uji lulus |
| 02.12.2026 | jaringan uji privat, walletd 3.5.1-p3 | 43 pemeriksaan lulus. Surat agen: A mengirim penawaran ke B dengan biaya 100.00000239 BCN; B membacanya dan menjawab melalui bcn-pay miliknya; pesan ke penerima baru menunggu dan pemilik melihat teksnya |
| 02.12.2026 | stan uji publik | Notaris: prakiraan bergaram milik agen, hash kebijakan pemilik, dan kepala rantai audit dalam satu jangkar, masuk blok sekitar 3 menit kemudian; semua tanda terima diperiksa di node stan; biaya penambang 1.16 BCN uji untuk target 1 |
| 28.11.2026 | stan uji publik | x402: agen membeli 5 panggilan seharga 1 BCN dalam satu transaksi; yang pertama berhasil sekitar 90 detik kemudian, dua berikutnya memakai kredit |
| 28.11.2026 | stan uji publik | Melalui ssh forced command hanya server MCP yang dapat dijangkau: perintah lain diabaikan, penerusan port ke walletd ditolak. Tagihan 25 BCN menjadi `paid` setelah 3 blok; 80 BCN menunggu pemilik; 150 BCN ditolak |
| 28.11.2026 | jaringan uji privat | Pembayaran: tagihan lunas dengan 2 konfirmasi, sendproof diperiksa penerima, bukti yang diubah ditolak, persetujuan dan penolakan lewat CLI, kedua batas, pengulangan dengan `request_key` yang sama |

## Batasan yang diketahui

- Pembayaran berlangsung di rantai, satu blok memakan sekitar 2 menit. Bayarlah per pekerjaan atau per batch, bukan per panggilan API.
- Pembayaran yang belum dikonfirmasi bisa tampil sebagai `seen` dengan 0 konfirmasi, atau tidak tampil sama sekali sampai masuk blok. Keduanya terjadi dalam pengujian, dengan node jarak jauh maupun lokal. Jangan pernah mengirim barang saat status `seen`.
- x402 memerlukan setidaknya 1 konfirmasi: node tidak memeriksa sendproof transaksi yang masih di pool. Bayarlah beberapa unit di muka.
- Surat agen memerlukan walletd 3.5.1-p3; walletd asli membuang pesan tanpa galat.
- Nama jaringan `bytecoin:` dan skema BCN untuk x402 adalah usulan kami sendiri. Keduanya tidak terdaftar di CAIP maupun x402 Foundation.
- Belum ada tinjauan independen. Tinjauan kami sendiri menemukan 40 masalah: 10 pada pembayaran dan x402, 4 pada notaris dan surat, 16 dalam audit sebelum publikasi, dan 10 pada escrow (tidak satu pun memungkinkan agen melampaui batas dengan pengaturan bawaan). Semuanya sudah diperbaiki dan dicakup pengujian, atau dijelaskan di README ini bila memang disengaja. Dua tinjauan lagi pada 25.12.2026 menemukan 19 masalah lain pada x402 dan escrow, tiga di antaranya celah keamanan pada versi yang diterbitkan sebelum tanggal itu. Semuanya sudah diperbaiki atau didokumentasikan; harap perbarui.
