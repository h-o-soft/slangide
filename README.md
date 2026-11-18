# SLANG IDE for ZX Spectrum Next

**ZX Spectrum Next だけで、プログラムを書いて、すぐ走らせて、NEX にできる開発環境です。**

English: [README.en.md](manual/README.en.md)

![SLANG IDE のエディタ。HELLO.SL を開いて、EXTEND W で NEX を書いたところ](manual/images/editor.png)

## これは何か

SLANG IDE は、Next の上で動くエディタとコンパイラです。PC もケーブルも要りません。

1. エディタでプログラムを書く。
2. **EXTEND R** を押すと、コンパイルして、すぐ走ります。
3. プログラムが終わると、エディタに戻ります。直して、また走らせます。
4. できたら **EXTEND W** で NEX にします。ブラウザから起動でき、人に渡すこともできます。

プログラムは SLANG という言語で書きます。

## SLANG とは

まず、短いプログラムを見てください。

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
| `VAR I;` | 変数 `I` を使います、と宣言します |
| `MAIN()` | プログラムはここから始まります |
| `BEGIN` 〜 `END;` | ひとまとまりの処理を囲みます |
| `PRINT("HELLO, WORLD!", /);` | 字を画面に出します。`/` は改行です |
| `FOR I = 1 TO 9` | `I` を 1 から 9 まで変えながら、次の `BEGIN` 〜 `END;` をくり返します |
| `PRINT(I, " X ", I, " = ", I * I, /);` | `1 X 1 = 1` のような行を出します |

BASIC を触ったことがあれば、違いは次の 3 つです。

- **行番号がありません。** 処理のまとまりは `BEGIN` と `END` で囲みます。`GOTO` の代わりに、名前を付けた関数を作って呼びます。
- **コンパイルしてから走ります。** 書いたものを一度に機械語に訳してから走らせるので、BASIC より速く動きます。
- **Next の機能を関数で呼べます。** スプライト、タイルマップ、Layer 2、AY の音、メモリのページなど。足りなければ、`#ASM` で Z80N のアセンブラをそのまま書けます。

SLANG は、1988 年に Oh!X で発表された S-OS の言語です。SLANG IDE は、それを Next の上で書いて動かせるようにしたものです。

## 何がうれしいか

- **Next 1 台で全部できます。** 書く、コンパイルする、走らせる、NEX にする、が Next の中で済みます。PC での作業も、ファイルの転送も要りません。
- **書いてすぐ試せます。** EXTEND R を押せばすぐ走ります。待たされる速さではありません。コンパイルのエラーがあれば、EXTEND E でその行へ飛べます。
- **機械語で動きます。** BASIC より速いので、ゲームのように画面を毎フレーム動かすプログラムも書けます。
- **Next の機能が使えます。** スプライト、タイルマップ、Layer 2、AY の音、Arkos Tracker の曲、ファイル、メモリのページ。見本の CATCH（下の写真）は、スプライト・タイル・効果音・ハイスコアのファイルを使ったゲームです。
- **NEX にして人に渡せます。** EXTEND W で書いた NEX は、IDE が無くてもブラウザから起動できます。絵や曲のデータも、NEX の中に入れられます。
- **安心して試せます。** 走らせる前に、テキストを自動で保存します。プログラムが固まって電源を切っても、次に起動したときに戻せます。

![見本の CATCH。ポッサムで落ちてくる玉を受けるゲーム](manual/images/catch.png)

## はじめの一歩

ダウンロードした zip を PC で開いてから、Next で次の 5 つをします。

1. zip の中の `SLANGIDE` フォルダの中身を、SD カードの `C:/SLANGIDE/` にコピーします（フォルダが無ければ作ります）。
2. NextZXOS のブラウザで `C:/SLANGIDE/SLANGIDE.NEX` を選んで ENTER。エディタが出ます。
3. **EXTEND**（CAPS SHIFT と SYMBOL SHIFT を一緒に押します）を押してから **L**。ファイルの一覧が出るので、`HELLO.SL` を選んで ENTER。
4. **EXTEND R**。画面に表が出て `PRESS A KEY` と出ます。何かキーを押すとエディタに戻ります。
5. `PRINT("HELLO, WORLD!", /);` の行の `HELLO, WORLD!` を好きな字に書き替えて、もう一度 EXTEND R。うまくいったら **EXTEND W** で `HELLO.NEX` を作ります。EXTEND Q で IDE を終え（`Go on anyway (Y/N)?` と聞かれたら、保存しないで終えるので Y）、ブラウザから `HELLO.NEX` を起動してみてください。

この先（保存、走らせた画面をもう一度見る、など）は、[user-guide.md](manual/user-guide.md) の「はじめてのプログラム」に続きます。

## 次にやること

見本のプログラムが 15 本入っています。この順に開いて、EXTEND R で走らせ、中を読んでみてください。

1. **基本**: HELLO → STARS（キーで動かす）→ FMANDEL（小数の計算）
2. **Next の画面**: PICTURE（絵）→ SPRITES（スプライト）→ TILES（タイルマップ）
3. **音とファイル**: SOUND（AY の音）→ MUSIC（Arkos Tracker の曲）→ REACT（ファイルに記録を残す）
4. **まとめ**: CATCH（ゲーム）。その先に BANKS（メモリのページ）、RAINBOW（`#ASM`）、MODULE（大きなプログラム）、FURUI、TONE

見本ごとの説明と操作は [samples.md](manual/samples.md) にあります。

## よく使うキー

| キー | すること |
|---|---|
| EXTEND R | コンパイルして走らせる |
| EXTEND E | コンパイルのエラーの行へ |
| EXTEND W | NEX を書く |
| EXTEND L | ファイルの一覧（開く、コピー、リネーム、削除） |
| EXTEND S | 保存 |
| EXTEND Q | IDE を終える |
| BREAK（CAPS SHIFT + SPACE） | 走っているプログラムを止める（少し長めに押す） |

全部のキーとコマンドは [user-guide.md](manual/user-guide.md) にあります。

## マニュアルの地図

| 知りたいこと | 読むもの |
|---|---|
| IDE の使い方の全部（キー、ファイル、保存、NEX、データのファイル、メモリ、困ったとき） | [user-guide.md](manual/user-guide.md) |
| 見本のプログラムの中身 | [samples.md](manual/samples.md) |
| SLANG の書き方の全部と、エラーの一覧 | [language.md](manual/language.md) |
| 画面・キー・スプライト・音などの関数 | [library.md](manual/library.md) |
| 小数（FLOAT）を使う | [float.md](manual/float.md) |
| アセンブラを書く（`#ASM`） | [asm.md](manual/asm.md) |

## 困ったとき

- **起動しない**（`SLANG IDE: startup failed`）: Next をリセットしてから、もう一度起動してください。
- **プログラムが止まらない**: BREAK（CAPS SHIFT + SPACE）を少し長めに押すと、エディタに戻ります。
- **固まってしまった**: 電源を切ってかまいません。次に起動したときに、走らせる前のテキストを戻すか聞かれます。
- ほかは [user-guide.md](manual/user-guide.md) の「つまずきやすい所」と「メッセージ」を見てください。

## 要るもの・制限

- ZX Spectrum Next（コア 3.1.10 以上、NextZXOS 2.08 以上。メモリは 1MB でも 2MB でも）と、書き込める SD カード。
- テキストは 64K まで。32K を越えるプログラムは、`#MODULE` で分けて書きます。
- IDE はメモリのページ 30〜55 を使います。ほかのソフトが使っていると起動しないので、そのときは Next をリセットしてください。
- PC 用の SLANG コンパイラと少し違うところがあります（[language.md](manual/language.md) の終わり）。
- 版と変わったことは、zip の中の `CHANGES.md` にあります。

## ライセンス

- SLANG IDE は MIT ライセンスです（zip の中の `LICENSE.txt`。リポジトリでは `LICENSE`）。
- 中に入っているほかの人のものは、`THIRD_PARTY_NOTICES.md` にまとめてあります（リポジトリでは `dist/` の中。`LICENSE-SLANG.txt`・`LICENSE-APACHE-2.0.txt` も `dist/` にあります）。
- **EXTEND W で作った NEX を人に配るときは、zip の中の `LICENSE-SLANG.txt` と `LICENSE-APACHE-2.0.txt` を一緒に付けてください。** 詳しくは `THIRD_PARTY_NOTICES.md` と、[user-guide.md](manual/user-guide.md) の「NEX にする」にあります。

## 連絡先・ダウンロード

- 不具合や質問は、GitHub の Issue へお願いします。
- 最新版の zip は、GitHub の Release にあります。
- リポジトリ: https://github.com/h-o-soft/zxslang
- 組み立て方・試験の仕方（IDE を直す人向け）: https://github.com/h-o-soft/zxslang/blob/main/docs/development.md
