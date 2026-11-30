# 第三者著作物および同梱コンポーネントのライセンス表記

SLANG IDE（MIT License、Copyright (c) 2026 OGINO Hiroshi、全文は `LICENSE.txt`）の配布物には、以下の第三者著作物および同梱コンポーネントが含まれています。

| コンポーネント / 著作物 | 収録箇所 | 出典・著作権表示 | ライセンス | ライセンス全文 |
|---|---|---|---|---|
| SLANG ランタイム | `SLANGIDE.NEX` 内部、`EXTEND W` で生成した NEX 内部 | SLANG-compiler（著作権表示は `LICENSE-SLANG.txt` のとおり。SLANG-compiler が取り込んだ第三者著作物の表記も同ファイルに含まれています） | MIT ほか | `LICENSE-SLANG.txt` |
| z80float（浮動小数点演算ライブラリ `libfloat`） | SLANG ランタイム内部（`FLOAT` を使用すると `EXTEND W` で生成した NEX にもリンクされます） | z80float（https://github.com/Zeda/z80float）、Copyright 2018 Zeda A.K. Thomas。SLANG 向けの改変・追加部分を含め、ファイル全体に Apache License 2.0 が適用されます。`mul16` は Runer112 によるコードで、z80float に含まれるコンポーネントです。著作権表記は z80float の記載に従います | Apache License 2.0 | `LICENSE-APACHE-2.0.txt` |
| フォントデータ | `SLANGIDE.NEX` 内部、`CONST __NOROM` 指定時の NEX 内部 | OGINO Hiroshi が LSX-Dodgers の Next 移植時に作成したフォント | MIT | `LICENSE.txt` |
| サンプル用画像・楽曲・効果音データ（`ZXNEXT.NXI`、`ZXNEXT.NXP`、`SPR.SPR`、`BLOCK.TIL`、`BLOCK.NXP`、`BGM.AKM`、`SE.AKX`） | `SLANGIDE/` | SLANG-compiler のサンプルから複製したもの（`SPR.SPR` のパターン 0 は OGINO Hiroshi による描き替え） | MIT | `LICENSE-SLANG.txt` |
| Arkos Tracker プレイヤー（`PSGAKM.BIN`） | `SLANGIDE/` | Arkos Tracker 3.7 の AKM プレイヤーを SLANG-compiler プロジェクトが Next 用にビルドしたもの。Copyright (c) 2016-2025 Julien Névo | MIT | `SLANGIDE/ARKOS.TXT` |

`LICENSE-SLANG.txt` および `LICENSE-APACHE-2.0.txt` は、SLANG-compiler からそのまま複製して収録しています。

## `EXTEND W` で生成した NEX ファイルを再配布する場合

`EXTEND W` で生成した NEX ファイルには、SLANG ランタイム（および IDE 用ランタイムコード）がリンクされます。

- **NEX ファイルを再配布する場合は、`LICENSE-SLANG.txt` と `LICENSE-APACHE-2.0.txt` を同梱してください。** これにより、どのコンポーネントがリンクされたかを個別に判別する手間を省けます。
- 本ソフトウェアの著作権者である OGINO Hiroshi が権利を有する部分（SLANG IDE 本体および SLANG ランタイムのうち OGINO Hiroshi による記述部分）については、再配布時の著作権表示およびライセンス添付を免除します。
- ただし、ランタイムには第三者の著作物も含まれています（例：浮動小数点 `FLOAT` は z80float 由来で Apache License 2.0）。第三者著作物に関する表示義務は上記の免除対象外のため、上記 2 つのライセンスファイルを同梱するのが確実です。
