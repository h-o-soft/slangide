# ほかの人のものと、そのライセンス

SLANG IDE（MIT、Copyright (c) 2026 OGINO Hiroshi。全文は `LICENSE.txt`）には、次のものが入っています。

| もの | どこに入っているか | 出典・著作権 | ライセンス | 全文 |
|---|---|---|---|---|
| SLANG のランタイム | `SLANGIDE.NEX` の中。EXTEND W で作った NEX の中 | SLANG-compiler（著作権の行は `LICENSE-SLANG.txt` のとおり。SLANG-compiler が取り込んだものの表示も、同じファイルにあります） | MIT ほか | `LICENSE-SLANG.txt` |
| z80float（浮動小数点の部品 `libfloat`） | SLANG のランタイムの中（FLOAT を使うと、EXTEND W で作った NEX にも入ります） | z80float（https://github.com/Zeda/z80float）、Copyright 2018 Zeda A.K. Thomas。SLANG のために変えた所・足した所も含めて、ファイルごと Apache License 2.0。`mul16` は Runer112 の作で、z80float に入っている部品です。表示は z80float のものに従います | Apache License 2.0 | `LICENSE-APACHE-2.0.txt` |
| 字（フォント） | `SLANGIDE.NEX` の中。`CONST __NOROM` の NEX の中 | OGINO Hiroshi が LSX-Dodgers の Next への移植のときに作った字 | MIT | `LICENSE.txt` |
| 見本の絵・曲・効果音（`ZXNEXT.NXI`、`ZXNEXT.NXP`、`SPR.SPR`、`BLOCK.TIL`、`BLOCK.NXP`、`BGM.AKM`、`SE.AKX`） | `SLANGIDE/` | SLANG-compiler の見本から写したもの（`SPR.SPR` のパターン 0 は、OGINO Hiroshi が描き替えたもの） | MIT | `LICENSE-SLANG.txt` |
| Arkos Tracker の再生部（`PSGAKM.BIN`） | `SLANGIDE/` | Arkos Tracker 3.7 の AKM の再生部を、SLANG-compiler のプロジェクトが Next 用に組んだもの。Copyright (c) 2016-2025 Julien Névo | MIT | `SLANGIDE/ARKOS.TXT` |

`LICENSE-SLANG.txt` と `LICENSE-APACHE-2.0.txt` は、SLANG-compiler のものを、そのまま写しています。

## EXTEND W で作った NEX を人に配るとき

EXTEND W で作った NEX には、SLANG のランタイム（と IDE の部品）が入ります。

- **NEX を配るときは、`LICENSE-SLANG.txt` と `LICENSE-APACHE-2.0.txt` を添えてください。** どの部品が入ったかを調べなくて済みます。
- OGINO Hiroshi が権利を持つ部分（SLANG IDE と、SLANG のランタイムのうち OGINO Hiroshi が書いた部分）については、著作権とライセンスの表示を添えなくてかまいません。
- ただし、ランタイムには第三者のものも入っています。たとえば浮動小数点（FLOAT）の部品は z80float 由来で、Apache License 2.0 です。第三者の部分の表示は、この例外では免除されません。上の 2 つのファイルを添えるのが確実です。
