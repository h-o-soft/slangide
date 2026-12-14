# SLANG IDE for ZX Spectrum Next

**ZX Spectrum Next 単体で、プログラムの編集・即時実行・NEX ファイル書き出しまで完結する開発環境です。**

English: [README.en.md](README.en.md)

![SLANG IDE のエディタ。HELLO.SL を開き、EXTEND W で NEX ファイルを書き出したところ](images/editor.png)

## 概要

SLANG IDE は、ZX Spectrum Next 上で動作するエディタ兼コンパイラです。PC も転送ケーブルも必要ありません。

1. エディタでプログラムを書きます。
2. **EXTEND R** を押すと、コンパイルしてそのまま実行できます。
3. プログラムが終了するとエディタに戻るので、修正してすぐ再実行できます。
4. 完成したら **EXTEND W** でスタンドアロンの NEX ファイルとして書き出せます。NextZXOS ブラウザから直接起動でき、他者への配布も可能です。

プログラムは **SLANG** という言語で書きます。

## SLANG について

まずは短いサンプルプログラムを見てください。

```
VAR I;
MAIN()
BEGIN
  PRINT("HELLO, WORLD!", /);
  FOR I = 1 TO 9
  BEGIN
    PRINT(I, " X ", I, " = ", I * I, /);
  END;
END;
```

| 行 | 意味 |
|---|---|
| `VAR I;` | 変数 `I` の使用を宣言する |
| `MAIN()` | プログラムの開始位置（メイン関数） |
| `BEGIN` 〜 `END;` | 処理のブロックを囲む |
| `PRINT("HELLO, WORLD!", /);` | 文字列を画面に表示する（`/` は改行） |
| `FOR I = 1 TO 9` | `I` を 1 から 9 まで変えながら次の `BEGIN` 〜 `END;` を繰り返す |
| `PRINT(I, " X ", I, " = ", I * I, /);` | `1 X 1 = 1` のような計算結果を表示する |

BASIC を触ったことがある方にとって、主な違いは次の 3 点です。

- **行番号がありません。** 処理のまとまりは `BEGIN` と `END` で囲みます。`GOTO` の代わりに、名前を付けた関数を定義して呼び出します。
- **事前にコンパイルして実行します。** ソースコードをまとめて機械語へ変換してから実行するため、BASIC よりはるかに高速に動作します。
- **Next のハードウェア機能を関数として呼び出せます。** スプライト、タイルマップ、Layer 2、AY サウンド、PCM、DMA、メモリページ切り替えなどに対応しています。さらに細かな制御が必要なら、`#ASM` でインライン Z80N アセンブリをそのまま記述できます。

SLANG は 1988 年に雑誌『Oh!X』で発表された S-OS 向けの言語です。SLANG IDE は、それを ZX Spectrum Next 実機上で開発・実行できるようにした環境です。

## 主な特徴

- **Next 実機 1 台で完結します。** 編集・コンパイル・実行・NEX ファイル化まですべて Next 上で完了し、PC での作業やファイル転送は不要です。
- **書いてすぐ試せます。** `EXTEND R` を押せば待たされることなくすぐ実行されます。コンパイルエラーがあっても、`EXTEND E` で該当行へ直接ジャンプできます。
- **機械語で高速に動作します。** BASIC より高速なため、アクションゲームのように毎フレーム画面を更新するプログラムも書けます。
- **Next の機能をそのまま活用できます。** スプライト、タイルマップ、Layer 2、AY サウンド、Arkos Tracker の楽曲、PCM（波形の音）、ファイル入出力、メモリページなどに対応しています。サンプルの `CATCH`（下のスクリーンショット）は、スプライト・タイルマップ・効果音・ハイスコア保存を組み合わせたゲームです。
- **NEX ファイルにして配布できます。** `EXTEND W` で書き出した NEX ファイルは、IDE なしで NextZXOS ブラウザから直接起動できます。画像や音楽データも NEX 内に同梱可能です。
- **安心して試行錯誤できます。** 実行前にソースコードを自動保存するため、プログラムがハングアップして電源を切っても、次回起動時に復元できます。

![サンプルの CATCH。ポッサムを操作して落ちてくる玉を受け止めるゲーム](images/catch.png)

## はじめの一歩

ダウンロードした ZIP を PC で展開したら、Next で次の 5 ステップを試してみてください。

1. ZIP 内の `SLANGIDE` フォルダの中身を、SD カードの `C:/SLANGIDE/` にコピーします（フォルダがなければ作成します）。
2. NextZXOS のブラウザで `C:/SLANGIDE/SLANGIDE.NEX` を選んで ENTER を押します。エディタが起動します（初期サンプルが入っており、`EXTEND R` ですぐ実行できます）。
3. **EXTEND**（`CAPS SHIFT` + `SYMBOL SHIFT`）を押してから **L** を押します。ファイラーが開くので、`HELLO.SL` を選んで ENTER を押します。
4. **EXTEND R** を押します。1 × 1 〜 9 × 9 の計算結果と `PRESS A KEY` が表示されるので、何かキーを押してエディタに戻ります。
5. `PRINT("HELLO, WORLD!", /);` の `HELLO, WORLD!` を好きな文字列に書き換えて、もう一度 `EXTEND R` で実行します。確認できたら **EXTEND W** で `HELLO.NEX` を書き出します。`EXTEND Q` で IDE を終了し（`Go on anyway (Y/N)?` と出たら保存せず終了するため `Y`）、ブラウザから `HELLO.NEX` を起動してみてください。

この先の操作（保存や直前の実行画面の再表示など）は、[user-guide.md](user-guide.md) の「はじめてのプログラム」で説明しています。

## サンプルプログラム

22 本のサンプルプログラムを同梱しています。次の順番で開いて `EXTEND R` で実行し、ソースコードを読んでみてください。

1. **基本**: `HELLO` → `STARS`（跳ね回る星とキーでの増減）→ `FMANDEL`（浮動小数点演算）→ `INPUT`（数値入力）
2. **Next のグラフィック**: `PICTURE`（Layer 2 画像表示）→ `L2DRAW`（Layer 2 に線・四角・点を描く）→ `SPRITES`（スプライト）→ `SPR16`（16 色スプライト）→ `TILES`（タイルマップ）
3. **サウンドとファイル**: `SOUND`（AY サウンド）→ `MUSIC`（Arkos Tracker 楽曲再生）→ `NEXTDAW`（NextDAW Pro の曲の再生。NextDAW Pro が必要）→ `PCM`（波形の音・効果音）→ `REACT`（ファイルへのベスト記録の保存）→ `PAGELOAD`（実行中に画像をファイルから読み込む）
4. **応用・まとめ**: `CATCH`（ミニゲーム）。さらに `BANKS`（メモリページ切り替え）、`DMA`（DMA によるコピーの速さ）、`RAINBOW`（`#ASM` インラインアセンブリ）、`MODULE`（大規模プログラム分割）、`FURUI`、`TONE`

各サンプルの内容と操作方法は [samples.md](samples.md) を参照してください。

## よく使うショートカットキー

| キー | 機能 |
|---|---|
| `EXTEND R` | コンパイルして実行 |
| `EXTEND E` | コンパイルエラーの行へ移動 |
| `EXTEND W` | NEX ファイルを書き出す |
| `EXTEND L` | ファイラーを開く（読み込み・コピー・リネーム・削除） |
| `EXTEND S` | 保存 |
| `EXTEND Q` | IDE を終了 |
| `BREAK`（`CAPS SHIFT + SPACE`） | 実行中のプログラムを中断（少し長めに押す） |

すべてのキー操作とコマンドは [user-guide.md](user-guide.md) にまとめています。

## マニュアル構成

| 目的 | 参照先 |
|---|---|
| IDE の全機能と使い方（キー操作、ファイラー、保存、NEX 書き出し、データ同梱、メモリ、トラブル対処） | [user-guide.md](user-guide.md) |
| 同梱サンプルプログラムの解説 | [samples.md](samples.md) |
| SLANG の言語仕様とコンパイルエラー一覧 | [language.md](language.md) |
| 画面・入力・スプライト・サウンド・ファイルなどのライブラリ関数 | [library.md](library.md) |
| 浮動小数点数（`FLOAT`）の使い方 | [float.md](float.md) |
| インラインアセンブリ（`#ASM`）の使い方 | [asm.md](asm.md) |

## トラブルシューティング

- **起動しない**（`SLANG IDE: startup failed`）: Next をリセットしてから再度起動してください。
- **プログラムが止まらない**: `BREAK`（`CAPS SHIFT + SPACE`）を少し長めに押すとエディタに戻ります。
- **ハングアップした**: そのまま電源を切ってかまいません。次回起動時に、実行前のソースコードを復元するか確認されます。
- その他の問題は [user-guide.md](user-guide.md) の「つまずきやすいポイント」と「メッセージ一覧」を参照してください。

## 動作要件と制限事項

- ZX Spectrum Next（コア 3.1.10 以上、NextZXOS 2.08 以上。メモリは 1MB / 2MB どちらにも対応）および書き込み可能な SD カード。
- ソースファイルの上限は 64KB です。32KB を超えるプログラムは `#MODULE` で分割して記述します。
- IDE は起動時にユーザープログラム用としてメモリページ 30〜55 を確保します。他のソフトが使用していると起動できないため、その場合は Next をリセットしてください。
- PC 版の SLANG コンパイラ（`slangc`）とは一部仕様が異なる箇所があります（[language.md](language.md) の末尾を参照）。
- バージョン情報と変更履歴は配布 ZIP 内の `CHANGES.md` を参照してください。

## ライセンス

- SLANG IDE 本体は MIT ライセンスです（配布 ZIP では `LICENSE.txt`、リポジトリでは `LICENSE`）。
- 同梱している第三者著作物（サードパーティ製コンポーネント）の一覧は `THIRD_PARTY_NOTICES.md` にまとめています（リポジトリでは `dist/` 配下にあり、`LICENSE-SLANG.txt`・`LICENSE-APACHE-2.0.txt` も同フォルダに収録されています）。
- **`EXTEND W` で生成した NEX ファイルを再配布する場合は、配布 ZIP 内の `LICENSE-SLANG.txt` と `LICENSE-APACHE-2.0.txt` を同梱してください。** 詳細は `THIRD_PARTY_NOTICES.md` および [user-guide.md](user-guide.md) の「NEX に書き出す（EXTEND W）」を参照してください。

## 連絡先・ダウンロード

- 不具合報告や質問は GitHub の Issue までお願いします。
- 最新版の配布 ZIP は GitHub Releases で公開しています。
- リポジトリ: https://github.com/h-o-soft/slangide
- ビルド方法・テスト方法（開発者向け）: https://github.com/h-o-soft/slangide/blob/main/docs/development.md
