# 第三者著作物および同梱コンポーネントのライセンス表記（X1 版）

SLANG IDE（MIT License、Copyright (c) 2026 OGINO Hiroshi、全文は `LICENSE.txt`）の X1 版配布物には、以下の第三者著作物および同梱コンポーネントが含まれています。

| コンポーネント / 著作物 | 収録箇所 | 出典・著作権表示 | ライセンス | ライセンス全文 |
|---|---|---|---|---|
| SLANG ランタイム | `SLANGIDE.DAT`・`SLANG.DAT` 内部（`SLANGX1.SLB`）、`ESC W` またはコマンドライン版 `SLANG` で生成した COM 内部 | SLANG-compiler（著作権表示は `LICENSE-SLANG.txt` のとおり。SLANG-compiler が取り込んだ第三者著作物の表記も同ファイルに含まれています） | MIT ほか | `LICENSE-SLANG.txt` |
| z80float（浮動小数点演算ライブラリ `libfloat`） | SLANG ランタイム内部（`FLOAT` を使用すると `ESC W` またはコマンドライン版 `SLANG` で生成した COM にもリンクされます） | z80float（https://github.com/Zeda/z80float）、Copyright 2018 Zeda A.K. Thomas。SLANG 向けの改変・追加部分を含め、ファイル全体に Apache License 2.0 が適用されます。`mul16` は Runer112 によるコードで、z80float に含まれるコンポーネントです。著作権表記は z80float の記載に従います | Apache License 2.0 | `LICENSE-APACHE-2.0.txt` |
| ライブラリ（`TILELIB.LIB`・`SPRLIB.LIB`・`CHIPLIB.LIB`・`UILIB.LIB`・`TILESPR.LIB`・`SOROBAN.LIB`） | `SLANGIDE/`（うち `TILELIB`・`SPRLIB`・`CHIPLIB`・`UILIB` の 4 つはビルド済み形式を `SLANGIDE.DAT`・`SLANG.DAT` 内部にも収録） | SLANG-compiler の `include/` から複製したもの | MIT | `LICENSE-SLANG.txt` |
| `GRAPH.LIB`・`GRAPHF.LIB`（グラフィックライブラリ） | `SLANGIDE/`（X1 版） | GRAPHIC LIBRARY V2.1、Programed by Junichi Kuroki（黒木淳一）。`GRAPHF.LIB` はこれに OGINO Hiroshi が `FLOAT` とカラー拡張を追加したもの。出典: https://github.com/medamap/GRAPH_LIB_FOR_S-OS_SWORD （バージョンは異なります）。SLANG-compiler の `include/` から複製したもの。Copyright (c) 2021 Medamap | MIT | `LICENSE-GRAPH_LIB.txt` |
| サンプル（`SLANGIDE/` 配下の `.SL`） | `SLANGIDE/` | SLANG-compiler のサンプルを複製してコメントを英語化したもの（`SAMPLES.md`）。`LINE.SL`・`MUSIC.SL` は本 IDE 向けに OGINO Hiroshi が作成したもの | MIT | `LICENSE-SLANG.txt`（`LINE.SL`・`MUSIC.SL` は `LICENSE.txt`） |
| サンプル用楽曲・効果音データ（`BGM.AKM`、`SE.AKX`） | `SLANGIDE/` | SLANG-compiler のサンプルから複製したもの | MIT | `LICENSE-SLANG.txt` |
| Arkos Tracker プレイヤー（`PSGAKM.BIN`） | `SLANGIDE/` | Arkos Tracker の AKM プレイヤー（SLANG-compiler の X1 用プレイヤー）を本配布向けに `8000H` 基準でビルドしたもの。Copyright (c) 2016-2025 Julien Névo | MIT | `SLANGIDE/ARKOS.TXT` |
| LSX-Dodgers 1.64 | `SLANGIDE.D88`・`SLANG.D88`・`SLANGIDE.VHD` 内部（ブート部およびシステムファイル） | LSX-Dodgers（https://github.com/tablacus/LSX-Dodgers）の X1 用システムディスク `ldsys.d88`（`ldsys_164.zip`）。Copyright (c) 1995 Gaku | MIT | `LICENSE-LSX-Dodgers.txt` |
| LD-hdd ブートローダ | `SLANGIDE.VHD` の先頭（HDD から LSX-Dodgers を起動する領域） | LD-hdd（https://github.com/ho-ogino/LD-hdd）の `ldhdd.py` により生成されたもの。Copyright (c) 2022 ho-ogino | MIT | `LICENSE-LD-hdd.txt` |

`LICENSE-SLANG.txt` および `LICENSE-APACHE-2.0.txt` は SLANG-compiler から、`LICENSE-GRAPH_LIB.txt`・`LICENSE-LSX-Dodgers.txt`・`LICENSE-LD-hdd.txt` は各出典リポジトリの LICENSE からそのまま複製して収録しています。

## MAGIC

MAGIC は X1 版のランタイム（`SLANGIDE.DAT` 内の `SLANGX1.SLB`）に収録されているグラフィックランタイムで、`GRAPH.LIB`・`GRAPHF.LIB` から呼び出されます（これらを使用すると `ESC W` またはコマンドライン版 `SLANG` で生成した COM にもリンクされます）。

```
MAGIC (graphics runtime)
Copyright (c) Kotori Yoshimura
The author retains the copyright and has waived enforcement, permitting free use.
```

## `ESC W` やコマンドライン版で生成した COM ファイルを再配布する場合

`ESC W` やコマンドライン版 `SLANG` で生成した COM ファイルには、SLANG ランタイム（および使用した場合は MAGIC）がリンクされます。

- **COM ファイルを再配布する場合は、`LICENSE-SLANG.txt` と `LICENSE-APACHE-2.0.txt` を同梱してください。** これにより、どのコンポーネントがリンクされたかを個別に判別する手間を省けます。
- **`GRAPH.LIB`・`GRAPHF.LIB` を `#INCLUDE` した COM ファイルにはそのコード（MIT、Copyright (c) 2021 Medamap）が含まれるため、`LICENSE-GRAPH_LIB.txt` も同梱してください。** その他のライブラリ（`TILELIB.LIB` など）のコードは SLANG-compiler 由来であり、`LICENSE-SLANG.txt` に含まれます。
- 本ソフトウェアの著作権者である OGINO Hiroshi が権利を有する部分（SLANG IDE 本体（コマンドライン版を含む）および SLANG ランタイムのうち OGINO Hiroshi による記述部分）については、再配布時の著作権表示およびライセンス添付を免除します。
- ただし、ランタイムには第三者の著作物も含まれています（例：浮動小数点 `FLOAT` は z80float 由来で Apache License 2.0）。第三者著作物に関する表示義務は上記の免除対象外のため、上記 2 つのライセンスファイルを同梱するのが確実です。
