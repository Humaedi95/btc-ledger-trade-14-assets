# BTC Ledger: Trade 14 Assets, Keep the Most BTC

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![Rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Humaedi95/btc-ledger-trade-14-assets/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![Reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Humaedi95/btc-ledger-trade-14-assets/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Bot trading paper deterministik untuk bounty make.fun "BTC Ledger: Trade 14
Assets, Keep the Most BTC". Bot membaca satu candle JSON per baris dari
stdin dan menjawab tepat satu keputusan per baris: `hold`, `buy`, atau
`sell` — untuk ETH, SOL, dan RAY yang dikutip dalam BTC.

Strategi: trend-following momentum per aset berbasis MA 8 vs MA 32 atas
harga close (pBTC), buy 30% dari total holdings saat MA pendek melintas ke
atas MA panjang dengan konfirmasi close di atas MA panjang, sell 100% saat
tren berbalik, plus drawdown guard 8% yang menjual semua posisi dan menahan
buy sampai pulih. Detail lengkap ada di [STRATEGY.md](STRATEGY.md).

Jalankan:

```sh
python3 main.py < candles.ndjson
```
