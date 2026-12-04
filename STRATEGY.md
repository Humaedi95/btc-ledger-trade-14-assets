# Strategy

Bot ini adalah trend follower momentum per aset, ditulis deterministik dari
nol berdasarkan RULES.txt kompetisi. Satu keputusan per candle: `hold`,
`buy` (pct 30), atau `sell` (pct 100).

## Data yang dipakai

Setiap baris input adalah satu candle 15 menit untuk satu aset (ETH, SOL,
atau RAY) dengan harga `close` dalam pBTC per unit. Bot hanya memakai harga
`close` dan `open` (untuk simulasi fill internal); `high`, `low`, dan
`volume` diabaikan karena tidak memengaruhi fill atau marking.

## Moving average crossover

Per aset, bot menyimpan seluruh riwayat harga close:

- **MA pendek**: rata-rata 8 close terakhir.
- **MA panjang**: rata-rata 32 close terakhir (sebelum 32 candle terkumpul,
  dipakai rata-rata dari semua close yang ada).

Sinyal dihitung dari posisi relatif kedua MA pada candle ini dibanding
candle sebelumnya:

- **BUY 30%** dari total holdings E saat MA pendek melintas ke atas MA
  panjang **dan** close terakhir berada di atas MA panjang. Persilangan
  saja tidak cukup — close harus mengonfirmasi tren naik.
- **SELL 100%** posisi aset itu saat MA pendek melintas ke bawah MA panjang
  **atau** close jatuh di bawah MA panjang. Posisi ditutup seluruhnya,
  tidak bertahap.

## Ukuran posisi dan saldo internal

Total holdings internal `E = saldo BTC + semua posisi dinilai pada close
terakhir`. Buy sebesar `floor(E * 30 / 100)` pBTC. Bot melacak saldo dan
posisi sendiri dengan aturan ledger yang sama: buy terisi di open candle
berikutnya dengan fee 0,3%, sell dinilai di close terakhir dan terisi di
open berikutnya. Buy ditolak internal bila spend melebihi saldo dikurangi
spend buy lain yang masih menunggu fill. Satu aset tidak pernah punya dua
order sell (atau dua buy) yang menunggu fill secara bersamaan.

## Drawdown guard

Bot melacak puncak `E` internal. Bila `E` turun 8% atau lebih dari puncak:

- Jual **semua** posisi ke BTC (sell 100 per aset yang masih punya posisi).
- Masuk mode cooldown: tidak ada buy baru sampai `E` kembali di atas 98%
  dari puncak, atau 24 candle telah berlalu sejak guard aktif.

Guard ini menjaga skor akhir, karena skor = BTC akhir × (1 − drawdown
terburuk).

## Warm-up dan determinisme

- Tidak ada trading pada 4 candle pertama per aset — bot mengumpulkan
  riwayat MA dulu.
- Tidak ada network, tidak ada randomness, tidak ada jam dinding. Semua
  hitungan memakai integer exact (pBTC). Dua run pada data yang sama selalu
  memberi keputusan yang identik di setiap baris candle.
- Bot membaca stdin sampai habis, menjawab tepat satu baris JSON per baris,
  lalu keluar bersih. Tidak ada output lain ke stdout.
